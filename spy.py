import requests
import time
import json
from datetime import datetime
from typing import Dict, Any, Optional, Set

class RobloxMonitor:
    def __init__(self, cookie: str, webhook_url: str):
        """
        Initialize the Roblox account monitor
        
        Args:
            cookie: Your .ROBLOSECURITY cookie
            webhook_url: Discord webhook URL
        """
        self.cookie = cookie
        self.webhook_url = webhook_url
        self.session = requests.Session()
        self.session.cookies['.ROBLOSECURITY'] = cookie
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        # Storage for previous states
        self.previous_state = {
            'robux': None,
            'premium': None,
            'friends_count': None,
            'followers_count': None,
            'following_count': None,
            'friend_requests': set(),
            'messages': set(),
            'inventory_count': {},
            'groups': set(),
            'group_requests': set(),
            'trades': set(),
            'notifications': set(),
            'favorites': {},
            'badges_count': None,
            'presence': None,
            'email_verified': None,
            'phone_verified': None,
            'pin_enabled': None,
            'description': None,
            'display_name': None,
        }
        
        self.user_id = None
        self.username = None
        self.csrf_token = None
        
    def get_csrf_token(self):
        """Get CSRF token for authenticated requests"""
        try:
            response = self.session.post('https://auth.roblox.com/v2/logout')
            if 'x-csrf-token' in response.headers:
                self.csrf_token = response.headers['x-csrf-token']
                self.session.headers['x-csrf-token'] = self.csrf_token
        except Exception as e:
            print(f"Error getting CSRF token: {e}")
    
    def send_discord_notification(self, title: str, description: str, color: int = 0x00ff00, fields: list = None):
        """Send notification to Discord webhook"""
        embed = {
            "title": title,
            "description": description,
            "color": color,
            "timestamp": datetime.utcnow().isoformat(),
            "footer": {
                "text": f"Roblox Monitor • {self.username}"
            }
        }
        
        if fields:
            embed["fields"] = fields
        
        payload = {"embeds": [embed]}
        
        try:
            response = requests.post(self.webhook_url, json=payload)
            if response.status_code != 204:
                print(f"Failed to send webhook: {response.status_code}")
        except Exception as e:
            print(f"Error sending webhook: {e}")
    
    def get_user_info(self) -> bool:
        """Get authenticated user information"""
        try:
            response = self.session.get('https://users.roblox.com/v1/users/authenticated')
            if response.status_code == 200:
                data = response.json()
                self.user_id = data['id']
                self.username = data['name']
                self.previous_state['display_name'] = data.get('displayName')
                self.previous_state['description'] = data.get('description', '')
                return True
            else:
                print(f"Failed to authenticate: {response.status_code}")
                return False
        except Exception as e:
            print(f"Error getting user info: {e}")
            return False
    
    def check_robux(self):
        """Monitor Robux balance changes"""
        try:
            response = self.session.get(f'https://economy.roblox.com/v1/users/{self.user_id}/currency')
            if response.status_code == 200:
                robux = response.json()['robux']
                
                if self.previous_state['robux'] is not None:
                    if robux != self.previous_state['robux']:
                        change = robux - self.previous_state['robux']
                        color = 0x00ff00 if change > 0 else 0xff0000
                        symbol = "+" if change > 0 else ""
                        self.send_discord_notification(
                            "💰 Robux Balance Changed",
                            f"**New Balance:** {robux:,} R$\n**Change:** {symbol}{change:,} R$",
                            color
                        )
                
                self.previous_state['robux'] = robux
        except Exception as e:
            print(f"Error checking Robux: {e}")
    
    def check_premium_status(self):
        """Monitor Premium membership status"""
        try:
            response = self.session.get(f'https://premiumfeatures.roblox.com/v1/users/{self.user_id}/validate-membership')
            if response.status_code == 200:
                premium = response.json()
                
                if self.previous_state['premium'] is not None:
                    if premium != self.previous_state['premium']:
                        if premium:
                            self.send_discord_notification(
                                "⭐ Premium Status Changed",
                                "Premium membership is now **ACTIVE**!",
                                0xffd700
                            )
                        else:
                            self.send_discord_notification(
                                "⭐ Premium Status Changed",
                                "Premium membership has **EXPIRED**",
                                0xff6b6b
                            )
                
                self.previous_state['premium'] = premium
        except Exception as e:
            print(f"Error checking Premium: {e}")
    
    def check_friend_requests(self):
        """Monitor friend requests"""
        try:
            response = self.session.get(
                f'https://friends.roblox.com/v1/users/{self.user_id}/friends/requests',
                params={'limit': 100}
            )
            if response.status_code == 200:
                requests_data = response.json()['data']
                current_requests = {req['id'] for req in requests_data}
                
                new_requests = current_requests - self.previous_state['friend_requests']
                if new_requests and self.previous_state['friend_requests']:
                    for req_data in requests_data:
                        if req_data['id'] in new_requests:
                            self.send_discord_notification(
                                "👥 New Friend Request",
                                f"**From:** [{req_data['username']}](https://www.roblox.com/users/{req_data['id']}/profile)\n"
                                f"**Display Name:** {req_data['displayName']}",
                                0x3498db
                            )
                
                self.previous_state['friend_requests'] = current_requests
        except Exception as e:
            print(f"Error checking friend requests: {e}")
    
    def check_messages(self):
        """Monitor private messages"""
        try:
            response = self.session.get(
                'https://privatemessages.roblox.com/v1/messages',
                params={'pageSize': 20, 'messageTab': 'Inbox'}
            )
            if response.status_code == 200:
                messages = response.json()['collection']
                current_messages = {msg['id'] for msg in messages}
                
                new_messages = current_messages - self.previous_state['messages']
                if new_messages and self.previous_state['messages']:
                    for msg in messages:
                        if msg['id'] in new_messages and not msg['isRead']:
                            body_preview = msg['body'][:150] + "..." if len(msg['body']) > 150 else msg['body']
                            self.send_discord_notification(
                                "📬 New Private Message",
                                f"**From:** {msg['sender']['name']}\n"
                                f"**Subject:** {msg['subject']}\n"
                                f"**Preview:** {body_preview}",
                                0x9b59b6
                            )
                
                self.previous_state['messages'] = current_messages
        except Exception as e:
            print(f"Error checking messages: {e}")
    
    def check_friends_count(self):
        """Monitor friends count changes"""
        try:
            response = self.session.get(f'https://friends.roblox.com/v1/users/{self.user_id}/friends/count')
            if response.status_code == 200:
                count = response.json()['count']
                
                if self.previous_state['friends_count'] is not None:
                    if count != self.previous_state['friends_count']:
                        change = count - self.previous_state['friends_count']
                        if change > 0:
                            self.send_discord_notification(
                                "✅ New Friend Added",
                                f"**Total Friends:** {count}\n**Change:** +{change}",
                                0x2ecc71
                            )
                        else:
                            self.send_discord_notification(
                                "❌ Friend Removed",
                                f"**Total Friends:** {count}\n**Change:** {change}",
                                0xe74c3c
                            )
                
                self.previous_state['friends_count'] = count
        except Exception as e:
            print(f"Error checking friends count: {e}")
    
    def check_followers(self):
        """Monitor follower count changes"""
        try:
            response = self.session.get(f'https://friends.roblox.com/v1/users/{self.user_id}/followers/count')
            if response.status_code == 200:
                count = response.json()['count']
                
                if self.previous_state['followers_count'] is not None:
                    if count != self.previous_state['followers_count']:
                        change = count - self.previous_state['followers_count']
                        color = 0x2ecc71 if change > 0 else 0xe74c3c
                        symbol = "+" if change > 0 else ""
                        self.send_discord_notification(
                            "👁️ Followers Changed",
                            f"**Total Followers:** {count:,}\n**Change:** {symbol}{change:,}",
                            color
                        )
                
                self.previous_state['followers_count'] = count
        except Exception as e:
            print(f"Error checking followers: {e}")
    
    def check_following(self):
        """Monitor following count changes"""
        try:
            response = self.session.get(f'https://friends.roblox.com/v1/users/{self.user_id}/followings/count')
            if response.status_code == 200:
                count = response.json()['count']
                
                if self.previous_state['following_count'] is not None:
                    if count != self.previous_state['following_count']:
                        change = count - self.previous_state['following_count']
                        color = 0x3498db
                        symbol = "+" if change > 0 else ""
                        self.send_discord_notification(
                            "🔔 Following Changed",
                            f"**Total Following:** {count:,}\n**Change:** {symbol}{change:,}",
                            color
                        )
                
                self.previous_state['following_count'] = count
        except Exception as e:
            print(f"Error checking following: {e}")
    
    def check_groups(self):
        """Monitor group membership changes"""
        try:
            response = self.session.get(f'https://groups.roblox.com/v1/users/{self.user_id}/groups/roles')
            if response.status_code == 200:
                groups = response.json()['data']
                current_groups = {g['group']['id'] for g in groups}
                
                new_groups = current_groups - self.previous_state['groups']
                removed_groups = self.previous_state['groups'] - current_groups
                
                if new_groups and self.previous_state['groups']:
                    for group in groups:
                        if group['group']['id'] in new_groups:
                            self.send_discord_notification(
                                "🏢 Joined New Group",
                                f"**Group:** {group['group']['name']}\n"
                                f"**Role:** {group['role']['name']}\n"
                                f"**Members:** {group['group'].get('memberCount', 'N/A'):,}",
                                0x3498db
                            )
                
                if removed_groups and self.previous_state['groups']:
                    self.send_discord_notification(
                        "🚪 Left Group",
                        f"You have left a group.\n**Groups count:** {len(current_groups)}",
                        0xe74c3c
                    )
                
                self.previous_state['groups'] = current_groups
        except Exception as e:
            print(f"Error checking groups: {e}")
    
    def check_group_join_requests(self):
        """Monitor group join requests"""
        try:
            response = self.session.get(f'https://groups.roblox.com/v1/user/groups/pending')
            if response.status_code == 200:
                requests_data = response.json()['data']
                current_requests = {req['group']['id'] for req in requests_data}
                
                new_requests = current_requests - self.previous_state['group_requests']
                
                if new_requests and self.previous_state['group_requests']:
                    for req in requests_data:
                        if req['group']['id'] in new_requests:
                            self.send_discord_notification(
                                "📋 New Group Join Request",
                                f"**Group:** {req['group']['name']}\n"
                                f"**Status:** Pending",
                                0xf39c12
                            )
                
                self.previous_state['group_requests'] = current_requests
        except Exception as e:
            print(f"Error checking group requests: {e}")
    
    def check_trades(self):
        """Monitor trade requests"""
        try:
            response = self.session.get(
                'https://trades.roblox.com/v1/trades/inbound',
                params={'limit': 10, 'sortOrder': 'Desc'}
            )
            if response.status_code == 200:
                trades = response.json()['data']
                current_trades = {trade['id'] for trade in trades}
                
                new_trades = current_trades - self.previous_state['trades']
                
                if new_trades and self.previous_state['trades']:
                    for trade in trades:
                        if trade['id'] in new_trades and trade['status'] == 'Open':
                            self.send_discord_notification(
                                "🔄 New Trade Request",
                                f"**From:** {trade['user']['name']}\n"
                                f"**Status:** {trade['status']}\n"
                                f"**Created:** {trade['created']}",
                                0xe67e22
                            )
                
                self.previous_state['trades'] = current_trades
        except Exception as e:
            print(f"Error checking trades: {e}")
    
    def check_inventory_assets(self):
        """Monitor inventory changes for different asset types"""
        asset_types = {
            'Hat': 8,
            'Gear': 19,
            'Face': 18,
            'TShirt': 2,
            'Shirt': 11,
            'Pants': 12,
            'Head': 17,
            'Animation': 24,
            'Emote': 61,
        }
        
        for asset_name, asset_type in asset_types.items():
            try:
                response = self.session.get(
                    f'https://inventory.roblox.com/v1/users/{self.user_id}/assets/collectibles',
                    params={'assetType': asset_type, 'limit': 10}
                )
                if response.status_code == 200:
                    items = response.json()['data']
                    count = len(items)
                    
                    if asset_name not in self.previous_state['inventory_count']:
                        self.previous_state['inventory_count'][asset_name] = count
                    elif count > self.previous_state['inventory_count'][asset_name]:
                        new_items = count - self.previous_state['inventory_count'][asset_name]
                        self.send_discord_notification(
                            "🎁 New Item Acquired",
                            f"**Type:** {asset_name}\n"
                            f"**New Items:** {new_items}",
                            0xf39c12
                        )
                        self.previous_state['inventory_count'][asset_name] = count
            except Exception as e:
                print(f"Error checking {asset_name} inventory: {e}")
    
    def check_badges(self):
        """Monitor badge count changes"""
        try:
            response = self.session.get(
                f'https://badges.roblox.com/v1/users/{self.user_id}/badges',
                params={'limit': 10, 'sortOrder': 'Desc'}
            )
            if response.status_code == 200:
                badges = response.json()['data']
                count = len(badges)
                
                if self.previous_state['badges_count'] is not None:
                    if count > self.previous_state['badges_count']:
                        new_count = count - self.previous_state['badges_count']
                        if badges:
                            latest_badge = badges[0]
                            self.send_discord_notification(
                                "🏆 New Badge Earned!",
                                f"**Badge:** {latest_badge['name']}\n"
                                f"**Description:** {latest_badge['description'][:100]}",
                                0xffd700
                            )
                
                self.previous_state['badges_count'] = count
        except Exception as e:
            print(f"Error checking badges: {e}")
    
    def check_favorites(self):
        """Monitor favorites changes"""
        fav_types = {
            'games': 'https://games.roblox.com/v2/users/{}/favorite/games',
            'assets': 'https://catalog.roblox.com/v1/favorites/users/{}/assets/Asset'
        }
        
        for fav_type, url_template in fav_types.items():
            try:
                response = self.session.get(
                    url_template.format(self.user_id),
                    params={'limit': 10}
                )
                if response.status_code == 200:
                    data = response.json()
                    items = data.get('data', [])
                    count = len(items)
                    
                    if fav_type not in self.previous_state['favorites']:
                        self.previous_state['favorites'][fav_type] = count
                    elif count > self.previous_state['favorites'][fav_type]:
                        new_count = count - self.previous_state['favorites'][fav_type]
                        self.send_discord_notification(
                            "⭐ New Favorite Added",
                            f"**Type:** {fav_type.capitalize()}\n"
                            f"**New Favorites:** {new_count}",
                            0xe91e63
                        )
                        self.previous_state['favorites'][fav_type] = count
            except Exception as e:
                print(f"Error checking {fav_type} favorites: {e}")
    
    def check_presence(self):
        """Monitor online/offline status and game activity"""
        try:
            response = self.session.post(
                'https://presence.roblox.com/v1/presence/users',
                json={'userIds': [self.user_id]}
            )
            if response.status_code == 200:
                presence = response.json()['userPresences'][0]
                current_presence = {
                    'type': presence['userPresenceType'],
                    'game': presence.get('placeId'),
                    'gameId': presence.get('gameId')
                }
                
                if self.previous_state['presence'] is not None:
                    # Check if status changed
                    if current_presence['type'] != self.previous_state['presence']['type']:
                        status_map = {0: 'Offline', 1: 'Online', 2: 'In-Game', 3: 'In-Studio'}
                        self.send_discord_notification(
                            "🔵 Status Changed",
                            f"**New Status:** {status_map.get(current_presence['type'], 'Unknown')}",
                            0x3498db
                        )
                    
                    # Check if game changed
                    if current_presence['game'] != self.previous_state['presence']['game']:
                        if current_presence['game']:
                            self.send_discord_notification(
                                "🎮 Now Playing",
                                f"**Game ID:** {current_presence['game']}\n"
                                f"[View Game](https://www.roblox.com/games/{current_presence['game']})",
                                0x9b59b6
                            )
                
                self.previous_state['presence'] = current_presence
        except Exception as e:
            print(f"Error checking presence: {e}")
    
    def check_account_settings(self):
        """Monitor account security settings"""
        try:
            response = self.session.get('https://accountsettings.roblox.com/v1/email')
            if response.status_code == 200:
                email_data = response.json()
                email_verified = email_data.get('verified', False)
                
                if self.previous_state['email_verified'] is not None:
                    if email_verified != self.previous_state['email_verified']:
                        status = "✅ VERIFIED" if email_verified else "❌ UNVERIFIED"
                        color = 0x2ecc71 if email_verified else 0xe74c3c
                        self.send_discord_notification(
                            "📧 Email Verification Status Changed",
                            f"**Status:** {status}",
                            color
                        )
                
                self.previous_state['email_verified'] = email_verified
        except Exception as e:
            print(f"Error checking account settings: {e}")
        
        # Check phone verification
        try:
            response = self.session.get('https://accountinformation.roblox.com/v1/phone')
            if response.status_code == 200:
                phone_data = response.json()
                phone_verified = phone_data.get('isVerified', False)
                
                if self.previous_state['phone_verified'] is not None:
                    if phone_verified != self.previous_state['phone_verified']:
                        status = "✅ VERIFIED" if phone_verified else "❌ UNVERIFIED"
                        color = 0x2ecc71 if phone_verified else 0xe74c3c
                        self.send_discord_notification(
                            "📱 Phone Verification Status Changed",
                            f"**Status:** {status}",
                            color
                        )
                
                self.previous_state['phone_verified'] = phone_verified
        except Exception as e:
            print(f"Error checking phone: {e}")
    
    def check_profile_changes(self):
        """Monitor profile description and display name changes"""
        try:
            response = self.session.get(f'https://users.roblox.com/v1/users/{self.user_id}')
            if response.status_code == 200:
                data = response.json()
                description = data.get('description', '')
                display_name = data.get('displayName', '')
                
                # Check description change
                if self.previous_state['description'] is not None:
                    if description != self.previous_state['description']:
                        self.send_discord_notification(
                            "📝 Profile Description Changed",
                            f"**New Description:**\n{description[:200] if description else '(Empty)'}",
                            0x3498db
                        )
                
                # Check display name change
                if self.previous_state['display_name'] is not None:
                    if display_name != self.previous_state['display_name']:
                        self.send_discord_notification(
                            "✏️ Display Name Changed",
                            f"**Old:** {self.previous_state['display_name']}\n**New:** {display_name}",
                            0x9b59b6
                        )
                
                self.previous_state['description'] = description
                self.previous_state['display_name'] = display_name
        except Exception as e:
            print(f"Error checking profile: {e}")
    
    def run(self, check_interval: int = 30):
        """
        Start monitoring the account
        
        Args:
            check_interval: Seconds between checks (default: 30)
        """
        print("Starting Roblox Account Monitor...")
        
        # Get CSRF token
        self.get_csrf_token()
        
        # Authenticate and get user info
        if not self.get_user_info():
            print("Failed to authenticate. Please check your cookie.")
            return
        
        print(f"Monitoring account: {self.username} (ID: {self.user_id})")
        self.send_discord_notification(
            "🚀 Monitor Started",
            f"Now monitoring Roblox account: **{self.username}**\n"
            f"User ID: {self.user_id}\n"
            f"Check interval: {check_interval} seconds\n\n"
            f"**Monitoring:**\n"
            f"• Robux & Premium\n"
            f"• Friends & Followers\n"
            f"• Messages & Notifications\n"
            f"• Groups & Trades\n"
            f"• Inventory & Badges\n"
            f"• Profile & Settings\n"
            f"• Game Activity",
            0x3498db
        )
        
        # Initial state population
        print("Populating initial state...")
        self.check_robux()
        self.check_premium_status()
        self.check_friend_requests()
        self.check_messages()
        self.check_friends_count()
        self.check_followers()
        self.check_following()
        self.check_groups()
        self.check_group_join_requests()
        self.check_trades()
        self.check_inventory_assets()
        self.check_badges()
        self.check_favorites()
        self.check_presence()
        self.check_account_settings()
        self.check_profile_changes()
        
        print("Monitor is now active. Press Ctrl+C to stop.\n")
        
        try:
            iteration = 0
            while True:
                iteration += 1
                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Check #{iteration} - Scanning all endpoints...")
                
                # Core account monitoring
                self.check_robux()
                self.check_premium_status()
                
                # Social monitoring
                self.check_friend_requests()
                self.check_messages()
                self.check_friends_count()
                self.check_followers()
                self.check_following()
                
                # Groups & trades
                self.check_groups()
                self.check_group_join_requests()
                self.check_trades()
                
                # Inventory & achievements
                self.check_inventory_assets()
                self.check_badges()
                self.check_favorites()
                
                # Activity & settings
                self.check_presence()
                self.check_account_settings()
                self.check_profile_changes()
                
                print(f"Check #{iteration} complete. Next check in {check_interval} seconds.\n")
                time.sleep(check_interval)
                
        except KeyboardInterrupt:
            print("\n\nStopping monitor...")
            self.send_discord_notification(
                "🛑 Monitor Stopped",
                "Roblox account monitoring has been stopped.",
                0xe74c3c
            )


if __name__ == "__main__":
    # Configuration
    ROBLOX_COOKIE = "YOUR_.ROBLOSECURITY_COOKIE_HERE"
    DISCORD_WEBHOOK = "YOUR_DISCORD_WEBHOOK_URL_HERE"
    CHECK_INTERVAL = 30  # seconds between checks (recommended: 30-60)
    
    # Create and run monitor
    monitor = RobloxMonitor(ROBLOX_COOKIE, DISCORD_WEBHOOK)
    monitor.run(CHECK_INTERVAL)
