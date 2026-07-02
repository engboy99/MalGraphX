import os
import argparse
import torch
import torch.nn.functional as F
import json
from torch_geometric.loader import DataLoader
from gnn_models import GCN, GIN
from malware_graph_dataset import get_train_val_test_loaders

def train(model, loader, optimizer, device):
    model.train()
    total_loss = 0
    correct = 0
    for data in loader:
        data = data.to(device)
        optimizer.zero_grad()
        # Use constant feature if missing
        if data.x is None:
            data.x = torch.ones((data.num_nodes, 1), device=device)
            
        out = model(data.x, data.edge_index, data.batch)
        loss = F.cross_entropy(out, data.y)
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * data.num_graphs
        pred = out.argmax(dim=1)
        correct += int((pred == data.y).sum())
    return total_loss / len(loader.dataset), correct / len(loader.dataset)

@torch.no_grad()
def test(model, loader, device):
    model.eval()
    total_loss = 0
    correct = 0
    for data in loader:
        data = data.to(device)
        if data.x is None:
            data.x = torch.ones((data.num_nodes, 1), device=device)
        out = model(data.x, data.edge_index, data.batch)
        total_loss += F.cross_entropy(out, data.y).item() * data.num_graphs
        pred = out.argmax(dim=1)
        correct += int((pred == data.y).sum())
    return total_loss / len(loader.dataset), correct / len(loader.dataset)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', type=str, default='GCN', choices=['GCN', 'GIN'])
    parser.add_argument('--epochs', type=int, default=100)
    parser.add_argument('--batch_size', type=int, default=64)
    parser.add_argument('--lr', type=float, default=0.001)
    parser.add_argument('--patience', type=int, default=20)
    parser.add_argument('--tool', type=str, required=True, choices=['angr', 'ghidra', 'radare2'])
    parser.add_argument('--graph-type', type=str, default='fcg', choices=['fcg', 'cfg'])
    parser.add_argument('--processed-dir', type=str, default='data/processed')
    parser.add_argument('--manifest', type=str, default='data/processed/balanced_manifest.txt')
    parser.add_argument('--output-json', type=str, default='results/classification_report/gnn_results.json')
    parser.add_argument('--weight-decay', type=float, default=1e-4)
    parser.add_argument('--binary', action='store_true')
    parser.add_argument('--hidden-channels', type=int, default=64)
    parser.add_argument('--num-layers', type=int, default=3)
    parser.add_argument('--checkpoint-suffix', type=str, default='')
    args = parser.parse_args()

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Using device: {device}")

    print(f"Loading {args.tool} {args.graph_type} dataset...")
    train_loader, val_loader, test_loader, dataset = get_train_val_test_loaders(
        processed_dir=args.processed_dir,
        tool=args.tool,
        graph_type=args.graph_type,
        manifest_path=args.manifest,
        batch_size=args.batch_size,
        binary_mode=args.binary,
    )

    num_features = dataset.num_node_features
    num_classes = dataset.num_classes

    if args.model == 'GCN':
        model = GCN(num_node_features=num_features, num_classes=num_classes,
                    hidden_channels=args.hidden_channels,
                    num_layers=args.num_layers).to(device)
    else:
        model = GIN(num_node_features=num_features, num_classes=num_classes,
                    hidden_channels=args.hidden_channels,
                    num_layers=args.num_layers).to(device)

    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode='min', factor=0.5, patience=10, min_lr=1e-6)

    best_val_loss = float('inf')
    best_val_acc = 0.0
    patience_counter = 0
    os.makedirs('models/checkpoints', exist_ok=True)
    binary_suffix = '_binary' if args.binary else ''
    save_path = (f'models/checkpoints/best_{args.model.lower()}_{args.tool}'
                 f'_{args.graph_type}{binary_suffix}{args.checkpoint_suffix}.pt')

    print(f"Starting training {args.model} for {args.epochs} epochs...")
    for epoch in range(1, args.epochs + 1):
        train_loss, train_acc = train(model, train_loader, optimizer, device)
        val_loss, val_acc = test(model, val_loader, device)
        scheduler.step(val_loss)

        print(f"Epoch: {epoch:03d}, Train Loss: {train_loss:.4f}, Train Acc: {train_acc:.4f}, "
              f"Val Loss: {val_loss:.4f}, Val Acc: {val_acc:.4f}")

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_val_acc = val_acc
            patience_counter = 0
            torch.save(model.state_dict(), save_path)
        else:
            patience_counter += 1
            if patience_counter >= args.patience:
                print(f"Early stopping triggered at epoch {epoch}")
                break

    if os.path.exists(save_path):
        model.load_state_dict(torch.load(save_path))
    test_loss, test_acc = test(model, test_loader, device)
    print(f"\nFinal Test Acc for {args.model} on {args.tool} {args.graph_type}: {test_acc:.4f}")

    # Save results to JSON for the matrix compilation
    os.makedirs(os.path.dirname(args.output_json), exist_ok=True)
    result = {
        'model': args.model,
        'tool': args.tool,
        'graph_type': args.graph_type,
        'test_accuracy': test_acc,
        'best_val_loss': best_val_loss,
        'best_val_acc': best_val_acc,
        'binary_mode': args.binary,
        'hidden_channels': args.hidden_channels,
        'num_layers': args.num_layers,
        'epochs_trained': epoch
    }
    
    # Append to existing results if file exists
    all_results = []
    if os.path.exists(args.output_json):
        try:
            with open(args.output_json, 'r') as f:
                all_results = json.load(f)
        except json.JSONDecodeError:
            pass
            
    # Update existing entry or append new one
    updated = False
    for i, r in enumerate(all_results):
        if r['model'] == args.model and r['tool'] == args.tool and r['graph_type'] == args.graph_type:
            all_results[i] = result
            updated = True
            break
            
    if not updated:
        all_results.append(result)
        
    with open(args.output_json, 'w') as f:
        json.dump(all_results, f, indent=2)
    print(f"Results saved to {args.output_json}")

if __name__ == '__main__':
    main()
