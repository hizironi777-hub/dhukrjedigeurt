#!/usr/bin/env python3
"""
Backend API Testing for Telegram Game Bot
Tests all API endpoints for the admin panel
"""

import requests
import sys
import json
from datetime import datetime

class TelegramGameBotTester:
    def __init__(self, base_url="https://tg-gaming-buddy.preview.emergentagent.com/api"):
        self.base_url = base_url
        self.tests_run = 0
        self.tests_passed = 0
        self.failed_tests = []

    def run_test(self, name, method, endpoint, expected_status=200, data=None, description=""):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}" if not endpoint.startswith('http') else endpoint
        headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        if description:
            print(f"   Description: {description}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=10)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers, timeout=10)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=10)

            success = response.status_code == expected_status
            
            if success:
                self.tests_passed += 1
                print(f"✅ PASSED - Status: {response.status_code}")
                
                # Try to parse JSON response
                try:
                    json_data = response.json()
                    print(f"   Response keys: {list(json_data.keys()) if isinstance(json_data, dict) else 'Non-dict response'}")
                    return True, json_data
                except:
                    print(f"   Response: {response.text[:200]}...")
                    return True, response.text
            else:
                print(f"❌ FAILED - Expected {expected_status}, got {response.status_code}")
                print(f"   Response: {response.text[:200]}...")
                self.failed_tests.append({
                    'name': name,
                    'expected': expected_status,
                    'actual': response.status_code,
                    'response': response.text[:200]
                })
                return False, {}

        except requests.exceptions.RequestException as e:
            print(f"❌ FAILED - Network Error: {str(e)}")
            self.failed_tests.append({
                'name': name,
                'error': str(e),
                'type': 'network_error'
            })
            return False, {}
        except Exception as e:
            print(f"❌ FAILED - Error: {str(e)}")
            self.failed_tests.append({
                'name': name,
                'error': str(e),
                'type': 'general_error'
            })
            return False, {}

    def test_root_endpoint(self):
        """Test root API endpoint"""
        return self.run_test(
            "Root API Endpoint",
            "GET",
            "",
            200,
            description="Check if API is running"
        )

    def test_stats_endpoint(self):
        """Test /api/stats endpoint"""
        return self.run_test(
            "Stats Endpoint",
            "GET", 
            "stats",
            200,
            description="Get bot statistics"
        )

    def test_users_endpoint(self):
        """Test /api/users endpoint"""
        return self.run_test(
            "Users Endpoint",
            "GET",
            "users",
            200,
            description="Get users list"
        )

    def test_leaderboard_endpoint(self):
        """Test /api/leaderboard endpoint"""
        return self.run_test(
            "Leaderboard Endpoint",
            "GET",
            "leaderboard",
            200,
            description="Get leaderboard data"
        )

    def test_game_configs_get(self):
        """Test GET /api/game-configs endpoint"""
        return self.run_test(
            "Game Configs GET",
            "GET",
            "game-configs",
            200,
            description="Get game configurations"
        )

    def test_game_configs_put(self):
        """Test PUT /api/game-configs endpoint"""
        test_data = {
            "game_type": "quiz",
            "enabled": False
        }
        success, response = self.run_test(
            "Game Configs PUT",
            "PUT",
            "game-configs",
            200,
            data=test_data,
            description="Toggle game enabled status"
        )
        
        # Test toggling back
        if success:
            test_data["enabled"] = True
            self.run_test(
                "Game Configs PUT (toggle back)",
                "PUT",
                "game-configs",
                200,
                data=test_data,
                description="Toggle game back to enabled"
            )
        
        return success, response

    def test_history_endpoint(self):
        """Test /api/history endpoint"""
        return self.run_test(
            "History Endpoint",
            "GET",
            "history",
            200,
            description="Get game history"
        )

    def test_games_endpoint(self):
        """Test /api/games endpoint (if exists)"""
        return self.run_test(
            "Games Endpoint",
            "GET",
            "games",
            200,
            description="Get games data"
        )

    def run_all_tests(self):
        """Run all backend API tests"""
        print("🚀 Starting Telegram Game Bot Backend API Tests")
        print(f"🌐 Testing against: {self.base_url}")
        print("=" * 60)

        # Test all endpoints
        self.test_root_endpoint()
        self.test_stats_endpoint()
        self.test_users_endpoint()
        self.test_leaderboard_endpoint()
        self.test_game_configs_get()
        self.test_game_configs_put()
        self.test_history_endpoint()
        self.test_games_endpoint()

        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 TEST SUMMARY")
        print(f"Tests run: {self.tests_run}")
        print(f"Tests passed: {self.tests_passed}")
        print(f"Tests failed: {self.tests_run - self.tests_passed}")
        print(f"Success rate: {(self.tests_passed/self.tests_run)*100:.1f}%")

        if self.failed_tests:
            print(f"\n❌ FAILED TESTS:")
            for test in self.failed_tests:
                error_msg = test.get('error', f"Status {test.get('actual')} (expected {test.get('expected')})")
                print(f"  - {test['name']}: {error_msg}") 

        return self.tests_passed == self.tests_run

def main():
    """Main test execution"""
    tester = TelegramGameBotTester()
    
    try:
        success = tester.run_all_tests()
        return 0 if success else 1
    except KeyboardInterrupt:
        print("\n\n⚠️ Tests interrupted by user")
        return 1
    except Exception as e:
        print(f"\n\n💥 Unexpected error: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())