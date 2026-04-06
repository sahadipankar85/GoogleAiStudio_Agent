import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from aegis_agent import SelfHealingAgent

def main():
    # 1. Setup Chrome Driver automatically
    options = webdriver.ChromeOptions()
    # options.add_argument("--headless") # Uncomment this if running in Vertex AI Studio
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--remote-debugging-port=9222") # Helps with Cloud stability
    # Point explicitly to the Chromium binary you installed
    options.binary_location = "/usr/bin/chromium"
    # driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    # Use the system service instead of the manager
    # Linux usually maps the driver to /usr/bin/chromedriver or /usr/lib/chromium-browser/chromedriver
    service = Service(executable_path="/usr/bin/chromedriver")
    
    try:
        driver = webdriver.Chrome(service=service, options=options)
        agent = SelfHealingAgent(driver)
        print("🚀 Starting AEGIS Test Suite...")
        driver.get("https://demoqa.com")
        driver.maximize_window()

        # Task 1: Click Elements Menu
        try:
            agent.heal_click("ElementsMenu", "Click on the Elements Card")
            time.sleep(5) # Pause to observe the blue/green highlight
        except Exception as e:
            print(f"⚠️ Failed to heal ElementsMenu: {e}")

        # Task 2: Click Text Box Link
        try:
            agent.heal_click("TextBoxLink", "Text Box link in the sidebar")
            time.sleep(2)
        except Exception as e:
            print(f"⚠️ Failed to heal TextBoxLink: {e}")

    finally:
        # 3. Clean up
        print("🧹 Cleaning up and checking for healed locators...")
        driver.quit()
        
        # 4. Commit all changes ONCE after all healing is done
        agent.commit_all_changes()

if __name__ == "__main__":
    main()