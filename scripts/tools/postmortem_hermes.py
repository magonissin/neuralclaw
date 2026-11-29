import sys
import os
import subprocess
import json
from datetime import datetime

# [HERMES V260] - SOVEREIGN COGNITIVE DISTILLATION
# Purpose: Analyze code mutations and calculate ROI for auto-skilling.

def get_git_diff():
    try:
        # Pega o diff do HEAD em relação ao commit anterior
        result = subprocess.run(['git', 'diff', 'HEAD~1', 'HEAD'], capture_output=True, text=True)
        return result.stdout
    except Exception as e:
        return f"Error gathering diff: {str(e)}"

def calculate_roi(diff_content):
    if not diff_content:
        return 0.0
    # Equação de ROI Hermes V260 (SImulated Logic)
    # ROI = (Lines Modified / Entropy Factor) * Confidence
    lines = diff_content.count('\n')
    complexity = 0.85 # Static for Phase 1
    confidence = 1.0
    
    roi_score = (lines * complexity) / 100 # Normalization logic
    return min(roi_score, 1.0)

def main():
    print("LOG: [HERMES] Initiating Postmortem Distillation...")
    
    diff = get_git_diff()
    score = calculate_roi(diff)
    
    result = {
        "timestamp": datetime.now().isoformat(),
        "mission_status": "ANALYZED",
        "roi_score": score,
        "recommendation": "SKILL_GENERATE" if score > 0.9 else "OBSERVE"
    }
    
    # Write to memory tier 2
    output_path = r"D:\neuralclaw\memory\metrics\last_postmortem.json"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, "w") as f:
        json.dump(result, f, indent=4)
        
    print(f"DONE: [HERMES] Distillation Complete. ROI Score: {score}")

if __name__ == "__main__":
    main()
