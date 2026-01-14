import asyncio
import os
import json
import time

# Use login_v2 instead of login
from bilibili_api import Credential, user, sync
from bilibili_api import login_v2
from bilibili_api.login_v2 import QrCodeLogin, QrCodeLoginEvents
from bilibili_api.user import User

CREDENTIAL_FILE = "data/credential.json"

class BilibiliClient:
    def __init__(self):
        self.credential = None
        self.user_id = None

    def load_credential(self):
        """Load credential from file if exists."""
        if os.path.exists(CREDENTIAL_FILE):
            try:
                with open(CREDENTIAL_FILE, 'r') as f:
                    data = json.load(f)
                    # Verify if fully populated
                    if "sessdata" in data and "bili_jct" in data and "buvid3" in data:
                        self.credential = Credential(
                            sessdata=data["sessdata"],
                            bili_jct=data["bili_jct"],
                            buvid3=data["buvid3"],
                            dedeuserid=data.get("dedeuserid", ""),
                            ac_time_value=data.get("ac_time_value", "")
                        )
                        self.user_id = data.get("dedeuserid")
                        if self.user_id:
                            print(f"Loaded credential for User ID: {self.user_id}")
                        else:
                            print("Loaded credential (User ID unknown)")
                        return True
            except Exception as e:
                print(f"Error loading credential: {e}")
        return False

    def save_credential(self, credential_obj):
        """Save credential to file."""
        if not os.path.exists("data"):
            os.makedirs("data")
            
        data = {
            "sessdata": credential_obj.sessdata,
            "bili_jct": credential_obj.bili_jct,
            "buvid3": credential_obj.buvid3,
            "dedeuserid": credential_obj.dedeuserid,
            "ac_time_value": credential_obj.ac_time_value
        }
        with open(CREDENTIAL_FILE, 'w') as f:
            json.dump(data, f, indent=4)
        print(f"Credential saved to {CREDENTIAL_FILE}")

    async def login_qrcode(self):
        """Perform QR Code login."""
        print("Starting QR Code login...")
        
        qr_login = QrCodeLogin()
        
        # Generate QR Code
        await qr_login.generate_qrcode()
        
        # Print QR Code to terminal
        print(qr_login.get_qrcode_terminal())
        print("Please scan the QR code with your Bilibili App.")
        
        while True:
            try:
                status = await qr_login.check_state()
                
                if status == QrCodeLoginEvents.SCAN:
                    print("\rStatus: Scanned, waiting for confirmation...", end="")
                elif status == QrCodeLoginEvents.CONF:
                    # Usually SCAN -> CONF is automatic or user clicks confirm
                    print("\rStatus: Confirmed...", end="")
                elif status == QrCodeLoginEvents.DONE:
                    print("\nLogin Successful!")
                    self.credential = qr_login.get_credential()
                    self.save_credential(self.credential)
                    return True
                elif status == QrCodeLoginEvents.TIMEOUT:
                    print("\nQR Code Expired. Please restart.")
                    return False
                
                await asyncio.sleep(2)
            except Exception as e:
                print(f"\nError checking login status: {e}")
                return False

    async def fetch_history(self, limit=None):
        """
        Fetch history using user.User.get_history
        """
        if not self.credential:
            raise Exception("No credential loaded. Please login first.")

        # Ensure we have a valid User ID for the User object
        # If not present in credential, fetch it
        if not self.user_id:
             # Try to Use a dummy user object to get self info
             # Note: API usually allows 'uid=0' or similar for self if cookies are present?
             # Or we can just try to fetch 'get_nav' or 'get_self_info'.
             try:
                 # 'get_nav' is a common call to check login status and get info
                 # It might be under 'user' module functions, or we construct a User with random ID to use its methods?
                 # Actually, usually getting history doesn't strictly require UID in the object if using cookie?
                 # BUT the library structure `User(uid=...)` implies it might needed.
                 # Let's try to get UID.
                 data = await user.get_self_info(self.credential)
                 self.user_id = data['mid']
                 self.credential.dedeuserid = str(self.user_id)
                 self.save_credential(self.credential)
             except Exception as e:
                 print(f"Warning: Could not fetch user info: {e}. Trying to proceed.")

        cur_user = user.User(uid=self.user_id if self.user_id else 0, credential=self.credential)
        
        cursor = None
        count = 0
        
        print(f"Fetching history...")
        
        while True:
            try:
                # Use get_self_history_new which supports cursor (view_at)
                # Returns: { "cursor": { "max": ..., "view_at": ... }, "list": [...] }
                res = await user.get_self_history_new(credential=self.credential, view_at=cursor)
                
                history_list = res.get('list', [])
                cursor_info = res.get('cursor', {})
                cursor = cursor_info.get('view_at', 0)
                
                if not history_list:
                    break
                    
                for item in history_list:
                    yield item
                    count += 1
                    if limit and count >= limit:
                        return

                if cursor == 0:
                    break
                    
                # Rate limit
                await asyncio.sleep(1.0) 
                
            except Exception as e:
                print(f"Error fetching history: {e}")
                break

if __name__ == "__main__":
    # Test entry point
    client = BilibiliClient()
    if not client.load_credential():
        pass
