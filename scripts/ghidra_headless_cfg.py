# This script runs inside Ghidra's headless analyzer (Jython environment)
# It extracts the Control Flow Graph (CFG) — basic blocks and branch edges.
# Takes an output JSON path as an argument.

import json
import sys

def extract_cfg(program, output_path):
    from ghidra.program.model.block import BasicBlockModel
    
    block_model = BasicBlockModel(program)
    
    nodes = []
    edges = []
    
    # Iterate over all basic blocks in the program
    block_iter = block_model.getCodeBlocks(monitor)
    
    while block_iter.hasNext():
        block = block_iter.next()
        
        block_addr = block.getMinAddress().toString()
        block_size = block.getMaxAddress().subtract(block.getMinAddress()) + 1
        
        # Get the function this block belongs to (if any)
        func = program.getFunctionManager().getFunctionContaining(block.getMinAddress())
        func_name = func.getName() if func else "unknown"
        
        nodes.append({
            'addr': block_addr,
            'size': int(block_size),
            'function': func_name
        })
        
        # Get all destination blocks (control flow edges)
        dest_iter = block.getDestinations(monitor)
        while dest_iter.hasNext():
            dest_ref = dest_iter.next()
            dest_addr = dest_ref.getDestinationAddress().toString()
            flow_type = dest_ref.getFlowType().toString()
            
            edges.append({
                'src': block_addr,
                'dst': dest_addr,
                'type': flow_type
            })
    
    cfg_data = {
        'nodes': nodes,
        'edges': edges
    }
    
    with open(output_path, 'w') as f:
        json.dump(cfg_data, f)

if __name__ == "__main__":
    args = getScriptArgs()
    if len(args) < 1:
        print("Usage: analyzeHeadless ... -postScript ghidra_headless_cfg.py <output_json_path>")
    else:
        output_path = args[0]
        extract_cfg(currentProgram, output_path)
        print("Ghidra CFG extraction complete.")
