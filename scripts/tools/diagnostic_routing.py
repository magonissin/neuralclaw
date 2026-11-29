import requests
import json

CDP_PORT = 9333
CDP_URL  = f"http://127.0.0.1:{CDP_PORT}"

def test_selection():
    try:
        r = requests.get(f"{CDP_URL}/json/list", timeout=5)
        targets = r.json()
        
        target = None
        priority_target = None
        
        print(f"--- Encontrados {len(targets)} targets ---")
        
        for t in targets:
            url = t.get("url", "").lower()
            title = t.get("title", "").lower()
            print(f"Target: {title} | URL: {url}")
            
            if "workbench.html" in url:
                if "neuralclaw" in title:
                    priority_target = t
                    print(f"  [+] Priority set: {title}")
        
        if priority_target:
            target = priority_target
            print(f"--- SELECIONADO (Priority): {target['title']} ---")
        else:
            for t in targets:
                if "workbench.html" in t.get("url", "").lower():
                    target = t
                    print(f"--- SELECIONADO (Default): {target['title']} ---")
                    break
                    
        return target
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_selection()
