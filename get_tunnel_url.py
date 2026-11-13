"""Helper to extract active Cloudflare Tunnel URL from metrics endpoint and print launch link."""
import re
import sys
import time
import urllib.request
import webbrowser

def main():
    ports = [20241, 20242, 20243, 20244, 20245]
    tunnel_url = None
    
    for _ in range(15):
        for port in ports:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=1.5) as resp:
                    content = resp.read().decode("utf-8")
                    match = re.search(r'userHostname="([^"]+)"', content)
                    if match:
                        tunnel_url = match.group(1)
                        break
            except Exception:
                continue
        if tunnel_url:
            break
        time.sleep(1)

    if not tunnel_url:
        print("[!] Could not auto-detect Cloudflare Tunnel URL within 15 seconds.")
        print("[!] Check the minimized 'Cloudflare Tunnel' console window.")
        return

    launch_url = f"https://frontend-jade-eight-97.vercel.app?api={tunnel_url}"
    print("================================================================")
    print("  JULIUS AI VIDEO ENGINE ONLINE & CONNECTED")
    print("================================================================")
    print(f"  Active Tunnel: {tunnel_url}")
    print(f"  Web App URL  : {launch_url}")
    print("================================================================")

    if "--open" in sys.argv:
        print("Launching Julius Web App in browser...")
        try:
            webbrowser.open(launch_url)
        except Exception:
            pass

if __name__ == "__main__":
    main()

