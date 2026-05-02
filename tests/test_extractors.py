import sys
import os
from pathlib import Path

# Add project root to Python path so we can import src modules
project_root = Path(__file__).resolve().parent.parent
sys.path.append(str(project_root))

from src.decompiler.angr_extractor import AngrExtractor
from src.decompiler.radare2_extractor import Radare2Extractor
from src.decompiler.ghidra_extractor import GhidraExtractor

def test_extractors():
    # We will use a standard Linux system binary for testing
    test_binary = "/bin/ls"
    
    if not os.path.exists(test_binary):
        print(f"[-] Test binary {test_binary} not found.")
        return

    print("=" * 50)
    print(f"[*] Testing Extractors on: {test_binary}")
    print("=" * 50)

    # 1. Test Angr
    print("\n[1] Testing AngrExtractor...")
    try:
        angr_ext = AngrExtractor(test_binary)
        graph = angr_ext.extract_cg()
        if graph:
            print(f"[+] Angr SUCCESS: Generated graph with {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges.")
        else:
            print("[-] Angr FAILED: Returned None.")
    except Exception as e:
        print(f"[-] Angr ERROR: {e}")

    # 2. Test Radare2
    print("\n[2] Testing Radare2Extractor...")
    try:
        r2_ext = Radare2Extractor(test_binary)
        graph = r2_ext.extract_cg()
        if graph:
            print(f"[+] Radare2 SUCCESS: Generated graph with {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges.")
        else:
            print("[-] Radare2 FAILED: Returned None.")
    except Exception as e:
        print(f"[-] Radare2 ERROR: {e}")

    # 3. Test Ghidra
    print("\n[3] Testing GhidraExtractor...")
    try:
        ghidra_ext = GhidraExtractor(test_binary)
        graph = ghidra_ext.extract_cg()
        if graph:
            print(f"[+] Ghidra SUCCESS: Generated graph with {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges.")
        else:
            print("[-] Ghidra FAILED: Returned None.")
    except Exception as e:
        print(f"[-] Ghidra ERROR: {e}")

    print("\n" + "=" * 50)
    print("[*] Testing complete.")

if __name__ == "__main__":
    test_extractors()
