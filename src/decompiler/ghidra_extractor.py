import os
import subprocess
import json
import tempfile
import networkx as nx
from pathlib import Path

class GhidraExtractor:
    def __init__(self, binary_path):
        self.binary_path = str(Path(binary_path).resolve())
        self.ghidra_home = os.environ.get('GHIDRA_HOME')
        
        if not self.ghidra_home:
            raise EnvironmentError("GHIDRA_HOME environment variable is not set. Please export GHIDRA_HOME=/path/to/ghidra")
            
        self.analyze_headless = os.path.join(self.ghidra_home, "support", "analyzeHeadless")
        
        # Ensure path uses correct extension if on Windows (.bat) or Linux (.sh)
        if os.name == 'nt' and not self.analyze_headless.endswith('.bat'):
             self.analyze_headless += ".bat"
             
        self.script_path = str((Path(__file__).parent.parent.parent / "scripts" / "ghidra_headless_script.py").resolve())

    def extract_cg(self):
        """Extracts the Call Graph using Ghidra Headless."""
        # Create a temporary directory for the Ghidra project and output JSON
        with tempfile.TemporaryDirectory() as temp_dir:
            project_dir = os.path.join(temp_dir, "ghidra_proj")
            os.makedirs(project_dir, exist_ok=True)
            output_json = os.path.join(temp_dir, "output.json")
            
            # Build the headless command
            cmd = [
                self.analyze_headless,
                project_dir,
                "TempProject",
                "-import", self.binary_path,
                "-postScript", self.script_path, output_json,
                "-deleteProject" # Clean up after
            ]
            
            # Build environment with JAVA_HOME
            ghidra_env = os.environ.copy()
            if not ghidra_env.get("JAVA_HOME"):
                ghidra_env["JAVA_HOME"] = "/usr/lib/jvm/java-21-openjdk-amd64"
                
            try:
                # Run Ghidra headless (can take a minute depending on the binary)
                subprocess.run(cmd, env=ghidra_env, capture_output=True, text=True, check=True)
                
                # Parse the output JSON
                if not os.path.exists(output_json):
                    print(f"[-] Ghidra did not produce the expected JSON output for {self.binary_path}.")
                    return None
                    
                with open(output_json, 'r') as f:
                    cg_data = json.load(f)
                    
                nx_graph = nx.DiGraph()
                for func in cg_data:
                    src_name = func.get('name')
                    nx_graph.add_node(src_name)
                    
                    if 'imports' in func:
                        for dst_name in func['imports']:
                            nx_graph.add_edge(src_name, dst_name)
                            
                return nx_graph
                
            except subprocess.CalledProcessError as e:
                print(f"[-] Ghidra extraction failed for {self.binary_path}.")
                print("STDOUT:", e.stdout)
                print("STDERR:", e.stderr)
                return None
            except Exception as e:
                print(f"[-] Error: {e}")
                return None

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        extractor = GhidraExtractor(sys.argv[1])
        graph = extractor.extract_cg()
        if graph:
            print(f"[+] Ghidra extracted Call Graph with {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges.")
