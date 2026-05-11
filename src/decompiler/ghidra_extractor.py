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
             
        self.cg_script_path = str((Path(__file__).parent.parent.parent / "scripts" / "ghidra_headless_script.py").resolve())
        self.cfg_script_path = str((Path(__file__).parent.parent.parent / "scripts" / "ghidra_headless_cfg.py").resolve())
        # Keep backward compat
        self.script_path = self.cg_script_path

    def _run_headless(self, script_path, output_json):
        """Run Ghidra headless with a given script and return the output JSON path."""
        with tempfile.TemporaryDirectory() as temp_dir:
            project_dir = os.path.join(temp_dir, "ghidra_proj")
            os.makedirs(project_dir, exist_ok=True)
            out_path = os.path.join(temp_dir, "output.json")

            cmd = [
                self.analyze_headless,
                project_dir,
                "TempProject",
                "-import", self.binary_path,
                "-postScript", script_path, out_path,
                "-deleteProject"
            ]

            ghidra_env = os.environ.copy()
            if not ghidra_env.get("JAVA_HOME"):
                ghidra_env["JAVA_HOME"] = "/home/binary_files/tools/jdk-21.0.2"

            try:
                proc = subprocess.Popen(
                    cmd, env=ghidra_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, preexec_fn=os.setsid  # Create new process group
                )
                try:
                    stdout, stderr = proc.communicate(timeout=600)
                    if proc.returncode != 0:
                        print(f"[-] Ghidra extraction failed for {self.binary_path}.")
                        return None
                except subprocess.TimeoutExpired:
                    # Kill the entire process group (shell + java children)
                    import signal
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                    proc.wait()
                    print(f"[-] Ghidra extraction timed out (10 mins) for {self.binary_path}.")
                    return None
            except Exception as e:
                print(f"[-] Ghidra headless execution error for {self.binary_path}: {e}")
                return None

            if not os.path.exists(out_path):
                print(f"[-] Ghidra did not produce the expected JSON output for {self.binary_path}.")
                return None

            with open(out_path, 'r') as f:
                return json.load(f)

    def extract_cg(self):
        """Extracts the Function Call Graph (FCG) using Ghidra Headless."""
        try:
            cg_data = self._run_headless(self.cg_script_path, "output.json")
            if cg_data is None:
                return None

            nx_graph = nx.DiGraph()
            for func in cg_data:
                src_name = func.get('name')
                nx_graph.add_node(src_name)

                if 'imports' in func:
                    for dst_name in func['imports']:
                        nx_graph.add_edge(src_name, dst_name)

            return nx_graph

        except subprocess.CalledProcessError as e:
            print(f"[-] Ghidra CG extraction failed for {self.binary_path}.")
            print("STDOUT:", e.stdout)
            print("STDERR:", e.stderr)
            return None
        except Exception as e:
            print(f"[-] Error: {e}")
            return None

    def extract_cfg(self):
        """Extracts the Basic Block Control Flow Graph (CFG) using Ghidra Headless."""
        try:
            cfg_data = self._run_headless(self.cfg_script_path, "output.json")
            if cfg_data is None:
                return None

            nx_graph = nx.DiGraph()

            # Add basic block nodes
            for node in cfg_data.get('nodes', []):
                nx_graph.add_node(node['addr'], size=node['size'], function=node['function'])

            # Add control flow edges
            for edge in cfg_data.get('edges', []):
                nx_graph.add_edge(edge['src'], edge['dst'], flow_type=edge['type'])

            return nx_graph

        except subprocess.CalledProcessError as e:
            print(f"[-] Ghidra CFG extraction failed for {self.binary_path}.")
            print("STDOUT:", e.stdout)
            print("STDERR:", e.stderr)
            return None
        except Exception as e:
            print(f"[-] Error: {e}")
            return None

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        mode = sys.argv[2] if len(sys.argv) > 2 else 'cg'
        extractor = GhidraExtractor(sys.argv[1])
        if mode == 'cfg':
            graph = extractor.extract_cfg()
            label = "CFG"
        else:
            graph = extractor.extract_cg()
            label = "Call Graph"
        if graph:
            print(f"[+] Ghidra extracted {label} with {graph.number_of_nodes()} nodes and {graph.number_of_edges()} edges.")
