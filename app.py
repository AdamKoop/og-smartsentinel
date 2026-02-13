import streamlit as st
import opengradient as og
import os
import re
import json
from streamlit_ace import st_ace

# -------------------------------
# Page config
# -------------------------------
st.set_page_config(page_title="SmartContract Auditor", page_icon="🛡️", layout="wide")
st.title("🛡️ SmartContract Auditor")
st.markdown(
    "Paste your Solidity smart contract and choose an AI model for analysis. "
    "The auditor will detect potential issues and provide recommendations."
)

# -------------------------------
# Test contract
# -------------------------------
TEST_CONTRACT = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract TestContract {
    uint256 private value;
    event ValueChanged(uint256 newValue);

    function setValue(uint256 _value) public {
        value = _value;
        emit ValueChanged(_value);
    }

    function getValue() public view returns (uint256) {
        return value;
    }
}
"""

# -------------------------------
# Layout columns
# -------------------------------
col1, col2 = st.columns([3, 1])

with col1:
    st.subheader("Smart Contract Editor")
    contract_code = st_ace(
        value=TEST_CONTRACT,
        language="solidity",
        theme="monokai",
        height=400,
        key="ace_editor"
    )

    # Model selection
    model_options = {
        "O4_MINI (fast, basic audit)": og.TEE_LLM.O4_MINI,
        "GPT-4O (deep audit)": og.TEE_LLM.GPT_4O,
    }
    selected_model_name = st.selectbox("Select AI model:", list(model_options.keys()))
    selected_model = model_options[selected_model_name]

    # Advanced settings
    st.markdown("**AI Settings:**")
    max_tokens = st.number_input("Max tokens", value=1000, min_value=100, max_value=4000, step=100)
    temperature = st.slider("Temperature", min_value=0.0, max_value=1.0, value=0.0, step=0.05)

    # Run audit button
    if st.button("Run Audit"):
        if not contract_code.strip():
            st.warning("Please enter smart contract code.")
        else:
            with st.spinner("Analyzing smart contract..."):
                try:
                    # API key
                    private_key = os.environ.get("OG_PRIVATE_KEY") or "0x4b457a160aa07c301c05851773f469722892c0d4d871d3bf72d4e676d86d1095"
                    client = og.Client(private_key=private_key)

                    # Prompt
                    prompt = f"""
Analyze the following Solidity smart contract. Detect all potential security issues
and provide recommendations for fixing them. Use Markdown lists.

Contract code:
{contract_code}
"""
                    # Call AI
                    result = client.llm.completion(
                        model=selected_model,
                        prompt=prompt,
                        max_tokens=max_tokens,
                        temperature=temperature
                    )

                    # Get output safely
                    output_text = getattr(result, "completion_output", None) or getattr(result, "output_text", None) or str(result)

                    # Highlight potentially dangerous lines
                    dangerous_patterns = ["unchecked", "transfer", "delegatecall", "reentrancy"]
                    dangerous_lines = []
                    for i, line in enumerate(contract_code.splitlines(), 1):
                        for pat in dangerous_patterns:
                            if pat in line:
                                dangerous_lines.append((i, line.strip(), pat))

                    # Display output
                    st.success("🧠 Audit completed!")
                    st.markdown("### AI Audit Results")
                    st.markdown(output_text)

                    # Show dangerous lines
                    if dangerous_lines:
                        st.markdown("### ⚠️ Potentially Dangerous Lines")
                        for idx, line, pat in dangerous_lines:
                            st.markdown(f"- Line {idx}: `{line}` (pattern: `{pat}`)")
                            if st.button(f"Show fix example for line {idx}", key=f"fix_{idx}"):
                                st.info(f"Example fix for `{pat}`: Use safe {pat} practice / checks before call.")

                    # Save audit history in session
                    if "audit_history" not in st.session_state:
                        st.session_state.audit_history = []

                    st.session_state.audit_history.append({
                        "model": selected_model_name,
                        "lines": len(contract_code.splitlines()),
                        "chars": len(contract_code),
                        "dangerous_lines": dangerous_lines,
                        "result": output_text
                    })

                    # JSON export
                    json_data = json.dumps(st.session_state.audit_history, ensure_ascii=False, indent=2)
                    st.download_button(
                        label="📥 Download audit history JSON",
                        data=json_data,
                        file_name="audit_history.json",
                        mime="application/json"
                    )

                except Exception as e:
                    st.error(f"Error during audit: {e}")

with col2:
    st.subheader("Contract Metrics")
    st.markdown(f"- Lines of code: {len(contract_code.splitlines())}")
    st.markdown(f"- Characters: {len(contract_code)}")

    # Functions
    func_count = len(re.findall(r'function\s+\w+', contract_code))
    st.markdown(f"- Number of functions: {func_count}")

    # Variables and visibility
    var_matches = re.findall(r'(uint\d*|address|bool|string)\s+(public|private|internal|external)?\s*\w*;', contract_code)
    st.markdown(f"- Number of variables: {len(var_matches)}")
    visibilities = [v[1] if v[1] else "default" for v in var_matches]
    if visibilities:
        st.markdown(f"- Variable visibility: {', '.join(visibilities)}")

    # Events
    event_count = len(re.findall(r'event\s+\w+', contract_code))
    st.markdown(f"- Number of events: {event_count}")

    # Structs
    struct_count = len(re.findall(r'struct\s+\w+', contract_code))
    st.markdown(f"- Number of structs: {struct_count}")

# -------------------------------
# Audit History
# -------------------------------
if st.session_state.get("audit_history"):
    st.markdown("### 🕒 Audit History (Current Session)")
    for idx, item in enumerate(reversed(st.session_state.audit_history[-5:]), 1):
        st.markdown(f"**{idx}. Model:** {item['model']} | Lines: {item['lines']} | Characters: {item['chars']} | Dangerous lines: {len(item['dangerous_lines'])}")
