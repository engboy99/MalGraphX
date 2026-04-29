# This script runs inside Ghidra's headless analyzer (Jython environment)
# It takes an output JSON path as an argument.

import json
import sys

def extract_call_graph(program, output_path):
    function_manager = program.getFunctionManager()
    functions = function_manager.getFunctions(True)
    
    graph_data = []
    
    for func in functions:
        func_name = func.getName()
        called_funcs = set()
        
        # Iterate over all called functions from this function
        called_funcs_iter = func.getCalledFunctions(monitor)
        for called_func in called_funcs_iter:
            called_funcs.add(called_func.getName())
            
        graph_data.append({
            'name': func_name,
            'imports': list(called_funcs)
        })
        
    with open(output_path, 'w') as f:
        json.dump(graph_data, f, indent=4)

if __name__ == "__main__":
    args = getScriptArgs()
    if len(args) < 1:
        print("Usage: analyzeHeadless ... -postScript ghidra_headless_script.py <output_json_path>")
    else:
        output_path = args[0]
        extract_call_graph(currentProgram, output_path)
        print("Ghidra headless extraction complete.")
