import angr
import networkx as nx
import logging

# Suppress excessive angr logging
logging.getLogger('angr').setLevel(logging.CRITICAL)

class AngrExtractor:
    def __init__(self, binary_path):
        self.binary_path = binary_path

    def extract_cfg(self):
        """Extracts the Basic Block Control Flow Graph (CFG) using Angr."""
        try:
            # Load the binary without loading shared libraries (faster)
            project = angr.Project(self.binary_path, load_options={'auto_load_libs': False})
            
            # Generate a fast CFG
            cfg = project.analyses.CFGFast()
            
            # Convert Angr's CFG to a NetworkX DiGraph
            nx_graph = nx.DiGraph()
            
            for node in cfg.graph.nodes():
                nx_graph.add_node(node.addr, name=node.name, size=node.size)
                
            for src, dst in cfg.graph.edges():
                nx_graph.add_edge(src.addr, dst.addr)
                
            return nx_graph
        except Exception as e:
            print(f"[-] Angr CFG extraction failed for {self.binary_path}: {e}")
            return None

    def extract_cg(self):
        """Extracts the Function Call Graph (FCG) using Angr."""
        try:
            project = angr.Project(self.binary_path, load_options={'auto_load_libs': False})
            # Generate CFG to build the function call graph in the Knowledge Base (KB)
            project.analyses.CFGFast()
            cg = project.kb.functions.callgraph
            
            nx_graph = nx.DiGraph()
            for src, dst in cg.edges():
                # Convert address integers to hex strings or function names
                src_func = project.kb.functions.get(src)
                dst_func = project.kb.functions.get(dst)
                
                src_name = src_func.name if src_func else hex(src)
                dst_name = dst_func.name if dst_func else hex(dst)
                
                nx_graph.add_edge(src_name, dst_name)
                
            return nx_graph
        except Exception as e:
            print(f"[-] Angr Call Graph extraction failed for {self.binary_path}: {e}")
            return None

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        extractor = AngrExtractor(sys.argv[1])
        graph = extractor.extract_cg()  # Using Call Graph by default for stability comparison
        if graph:
            print(f"[+] Angr extracted Call Graph with {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges.")
