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

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        extractor = Radare2Extractor(sys.argv[1])
        graph = extractor.extract_cg()
        if graph:
            print(f"[+] Radare2 extracted Call Graph with {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges.")
