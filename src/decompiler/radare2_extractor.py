import r2pipe
import networkx as nx
import json

class Radare2Extractor:
    def __init__(self, binary_path):
        self.binary_path = binary_path

    def extract_cg(self):
        """Extracts the Call Graph using Radare2."""
        try:
            # Open binary in r2 and analyze
            # -2 disables stderr to keep the console clean
            r2 = r2pipe.open(self.binary_path, flags=['-2'])
            r2.cmd('aaa') # Analyze all
            
            # Get Global Call Graph in JSON format
            cg_json_str = r2.cmd('agCj')
            
            if not cg_json_str:
                print(f"[-] Radare2 returned empty Call Graph for {self.binary_path}")
                r2.quit()
                return None
                
            cg_data = json.loads(cg_json_str)
            
            nx_graph = nx.DiGraph()
            
            # r2 agcj returns a list of dictionaries with 'name', 'imports' (list of called funcs)
            for func in cg_data:
                src_name = func.get('name')
                nx_graph.add_node(src_name)
                
                if 'imports' in func:
                    for dst_name in func['imports']:
                        nx_graph.add_edge(src_name, dst_name)
                        
            r2.quit()
            return nx_graph
            
        except Exception as e:
            print(f"[-] Radare2 extraction failed for {self.binary_path}: {e}")
            return None

    def extract_cfg(self):
        """Extracts the Basic Block Control Flow Graph (CFG) using Radare2.

        Uses `aflj` to list all functions, then `afbj @addr` for each
        function to get basic blocks with jump/fail branch targets.
        """
        try:
            r2 = r2pipe.open(self.binary_path, flags=['-2'])
            r2.cmd('aaa')  # Analyze all

            # Get list of all functions
            funcs_json = r2.cmd('aflj')
            if not funcs_json:
                print(f"[-] Radare2 returned empty function list for {self.binary_path}")
                r2.quit()
                return None

            funcs = json.loads(funcs_json)
            nx_graph = nx.DiGraph()

            for func in funcs:
                func_addr = func.get('offset', func.get('addr'))
                if func_addr is None:
                    continue
                
                func_name = func.get('name', hex(func_addr))

                # Get basic blocks for this function
                bb_json = r2.cmd(f'afbj @{func_addr}')
                if not bb_json:
                    continue

                try:
                    blocks = json.loads(bb_json)
                except json.JSONDecodeError:
                    continue

                for block in blocks:
                    block_addr = block.get('addr')
                    block_size = block.get('size', 0)

                    nx_graph.add_node(
                        block_addr,
                        size=block_size,
                        function=func_name
                    )

                    # 'jump' = branch target (taken / unconditional)
                    if 'jump' in block and block['jump'] != 0:
                        nx_graph.add_edge(block_addr, block['jump'], flow_type='jump')

                    # 'fail' = fall-through target (branch not taken)
                    if 'fail' in block and block['fail'] != 0:
                        nx_graph.add_edge(block_addr, block['fail'], flow_type='fail')

            r2.quit()
            return nx_graph

        except Exception as e:
            print(f"[-] Radare2 CFG extraction failed for {self.binary_path}: {e}")
            return None

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        mode = sys.argv[2] if len(sys.argv) > 2 else 'cg'
        extractor = Radare2Extractor(sys.argv[1])
        if mode == 'cfg':
            graph = extractor.extract_cfg()
            label = "CFG"
        else:
            graph = extractor.extract_cg()
            label = "Call Graph"
        if graph:
            print(f"[+] Radare2 extracted {label} with {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges.")

