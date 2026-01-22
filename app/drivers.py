import json
import re

# --- HELPER: PARSE C++ SIGNATURE ---
def parse_cpp_signature(code: str):
    """
    Scans user code to find Method Name and Argument Types.
    Example: "vector<int> twoSum(vector<int>& nums, int target)"
    Returns: ("twoSum", ["vector<int>", "int"])
    """
    match = re.search(r'(?:[\w<>:]+)\s+(\w+)\s*\(([^)]*)\)', code)
    if not match:
        return "solve", [] 
        
    method_name = match.group(1)
    args_str = match.group(2)
    
    arg_types = []
    if args_str.strip():
        raw_args = args_str.split(',')
        for arg in raw_args:
            parts = arg.strip().split()
            if len(parts) > 0:
                raw_type = " ".join(parts[:-1])
                clean_type = raw_type.replace('&', '').strip()
                arg_types.append(clean_type)
    return method_name, arg_types

# --- PYTHON DRIVER GENERATOR ---
def generate_python_driver(user_code: str, test_cases: list) -> str:
    return f"""
# --- LEETCODE ENVIRONMENT INJECTION ---
import sys
import json
import math
import collections
import functools
import heapq
import itertools
import operator
import bisect
import string
import random
from collections import Counter, defaultdict, deque
from functools import lru_cache, reduce
from heapq import heapify, heappush, heappop, heappushpop
from typing import * # --------------------------------------

# --- USER CODE ---
{user_code}
# --- END USER CODE ---

def run_tests():
    try:
        sol = Solution()
        # Reflection to find method
        method_name = [m for m in dir(sol) if not m.startswith('__')][0]
        method = getattr(sol, method_name)
    except Exception as e:
        print(json.dumps({{"error": f"Init Error: {{e}}" }}))
        return

    tests = {json.dumps(test_cases)}
    passed = 0
    logs = []
    import time
    start_time = time.time()
    
    for i, t in enumerate(tests):
        try:
            # Parse Input
            input_dict = eval(f"dict({{t['input']}})")
            args = list(input_dict.values())
            
            # Call Method
            user_result = method(*args)
            
            # Compare Output
            raw_out = t['output']
            if raw_out == "None": expected = None
            else: 
                expected = eval(raw_out.replace('true','True').replace('false','False'))
            
            if user_result == expected:
                passed += 1
                if i < 3: logs.append(f"Test {{i+1}}: PASS") 
            else:
                if len(logs) < 10: 
                    logs.append(f"Test {{i+1}}: FAIL. Expected {{expected}}, Got {{user_result}}")
                
        except Exception as e:
            logs.append(f"Test {{i+1}}: ERROR {{e}}")

    end_time = time.time()
    duration = end_time - start_time
    
    print(json.dumps({{
        "passed": passed, "total": len(tests), "logs": logs, "time": duration
    }}))

if __name__ == "__main__":
    run_tests()
"""

# --- C++ DRIVER GENERATOR ---
# --- C++ DRIVER GENERATOR ---
def generate_cpp_driver(user_code: str, num_test_cases: int) -> str:
    # 1. Detect Signature
    method_name, arg_types = parse_cpp_signature(user_code)

    # 2. Generate Variable Declarations & Reads
    declarations = ""
    reads = ""
    func_args = []
    
    for idx, type_name in enumerate(arg_types):
        var_name = f"arg{idx}";
        declarations += f"{type_name} {var_name};\n"
        reads += f"StreamReader::read({var_name});\n"
        func_args.append(var_name)
        
    args_str = ", ".join(func_args)

    # 3. Inject into Template
    return f"""
#include <iostream>
#include <vector>
#include <string>
#include <sstream>
#include <algorithm>
#include <map>
#include <set>
#include <unordered_map>
#include <unordered_set>
#include <queue>
#include <stack>
#include <cmath>
#include <climits>
#include <iomanip>
#include <numeric>

using namespace std;

// --- USER CODE ---
{user_code}
// --- END USER CODE ---

// --- GENERIC STREAM READER ---
struct StreamReader {{
    template<typename T> static void read(T& val) {{ cin >> val; }}
    
    // Special handling for Strings (quoted)
    static void read(string& val) {{ cin >> quoted(val); }}

    template<typename T> static void read(vector<T>& vec) {{
        int size;
        cin >> size;
        vec.resize(size);
        for(int i=0; i<size; i++) read(vec[i]);
    }}
}};

// --- OUTPUT PRINTER ---
template<typename T> void print_res(const T& val) {{ cout << val; }}
template<typename T> void print_res(const vector<T>& vec) {{
    cout << "[";
    for(size_t i=0; i<vec.size(); ++i) {{
        cout << vec[i] << (i < vec.size()-1 ? ", " : "");
    }}
    cout << "]";
}}

int main() {{
    // OPTIMIZATION: Speed up I/O
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    
    for(int i=0; i < {num_test_cases}; i++) {{
        // CRITICAL FIX: Instantiate Solution INSIDE the loop.
        // This ensures a clean state (empty class vars) for every test case.
        Solution sol; 

        {declarations}
        {reads}
        
        auto result = sol.{method_name}({args_str});
        
        cout << "TEST_OUT:";
        print_res(result);
        
        // CRITICAL FIX: Force flush buffer so we see logs even if next test crashes
        cout << endl << flush; 
    }}
    return 0;
}}
"""