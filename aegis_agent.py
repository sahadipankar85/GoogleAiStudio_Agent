import os
import json
import time
import re
from dotenv import load_dotenv
import google.generativeai as genai
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import InvalidSelectorException
from git_manager import GitManager  # Import the Git logic

# Load environment variables from .env
load_dotenv()

class SelfHealingAgent:
    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, 10)
        load_dotenv(dotenv_path='/home/jupyter/.env')
        # Configure Gemini API
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("❌ GOOGLE_API_KEY not found. Please check your .env file.")
            
        genai.configure(api_key=api_key)
        
        # FIX: Explicitly using gemini-1.5-flash for maximum stability in v1beta/v1
        # self.model = genai.GenerativeModel('gemini-2.5-flash')
        self.model = genai.GenerativeModel('gemini-flash-latest')
        
        self.repo_path = "locators.json"
        self.locator_repo = self.load_repo()
        self.changed_locators = {}
        self.failed_locators = {}

    def load_repo(self):
        if os.path.exists(self.repo_path):
            with open(self.repo_path, 'r') as f:
                try:
                    return json.load(f)
                except json.JSONDecodeError:
                    return {}
        return {}

    def save_repo(self):
        with open(self.repo_path, 'w') as f:
            json.dump(self.locator_repo, f, indent=4)

    def capture_pruned_context(self):
        """Captures essential DOM attributes to provide semantic context to the AI."""
        scan_script = """
        return Array.from(document.querySelectorAll('button, a, input, span, li, h5, div[role="button"]'))
          .filter(el => el.offsetWidth > 0 && el.offsetHeight > 0)
          .slice(0, 60)
          .map(el => {
            const attr = {};
            ['id', 'class', 'name', 'type', 'placeholder', 'role', 'title'].forEach(a => {
              if(el.getAttribute(a)) attr[a] = el.getAttribute(a);
            });
            return JSON.stringify({
              tag: el.tagName.toLowerCase(),
              text: (el.innerText || el.textContent || '').trim().substring(0, 40),
              attributes: attr
            });
          }).join('\\n');
        """
        return self.driver.execute_script(scan_script)

    def request_heal_with_retry(self, description, broken_xpath, context):
        """Requests a new XPath from Gemini with exponential backoff for rate limits."""
        prompt = f"""
        ### ROLE: Expert Selenium Automation Engineer
        ### TASK: Repair a broken XPath locator.
        ### BROKEN LOCATOR: {broken_xpath}
        ### ELEMENT INTENT: {description}
        ### CURRENT DOM DATA (JSON):
        {context}

        ### INSTRUCTIONS:
        1. Analyze why the broken locator failed.
        2. Find the element in the DOM Data that semantically matches the 'ELEMENT INTENT'.
        3. Generate a stable, unique XPath using normalize-space() for text or stable IDs.
        4. Return ONLY the XPath string starting with //.
        XPATH: //"""

        max_retries = 3
        wait_time = 2.5

        for i in range(max_retries):
            try:
                # generate_content is the standard method for Gemini Pro/Flash
                response = self.model.generate_content(prompt)
                return self.clean_xpath("//" + response.text)
            except Exception as e:
                if "429" in str(e):
                    print(f"⚠️ Quota hit. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                    wait_time *= 2
                else:
                    print(f"⚠️ AI Error: {e}")
        return None

    def heal_click(self, element_key, description):
        """Attempts a standard click; if it fails, initiates AI-powered self-healing."""
        xpath = self.locator_repo.get(element_key, "//*")
        
        try:
            elements = self.driver.find_elements(By.XPATH, xpath)
            # Check if element is present and has valid syntax
            if elements and xpath != "":
                el = self.wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
                self.highlight(el, "green")
                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                time.sleep(1) 
                self.driver.execute_script("arguments[0].click();", el)
                return

            print(f"❌ Element [{element_key}] missing or invalid. Initiating AI Recovery...")
            context = self.capture_pruned_context()
            healed_xpath = self.request_heal_with_retry(description, xpath, context)

            if self.validate_and_execute(element_key, healed_xpath):
                print(f"✅ AI Healed successfully: {element_key}")
            else:
                self.failed_locators[element_key] = "Healing failed - no match found."
        
        except InvalidSelectorException:
            print(f"❌ Repo contains invalid XPath for [{element_key}]. Forcing AI fix...")
            context = self.capture_pruned_context()
            healed_xpath = self.request_heal_with_retry(description, xpath, context)
            if self.validate_and_execute(element_key, healed_xpath):
                print(f"✅ AI Healed successfully (Fixed Syntax): {element_key}")
            else:
                self.failed_locators[element_key] = "Invalid Repo XPath and AI could not recover."
        except Exception as e:
            print(f"⚠️ Unexpected Error during healClick: {e}")

    def validate_and_execute(self, key, xpath):
        """Validates the AI-generated XPath and updates the local repository."""
        if not xpath or not xpath.startswith("//"): return False
        
        # Convert brittle text matches to resilient normalized matches
        if "text()=" in xpath:
            xpath = xpath.replace("text()=", "normalize-space()=")

        try:
            elements = self.driver.find_elements(By.XPATH, xpath)
            if elements:
                el = elements[0]
                self.highlight(el, "blue")
                
                # Update repository if the locator changed
                if xpath != self.locator_repo.get(key):
                    self.locator_repo[key] = xpath
                    self.changed_locators[key] = xpath
                    self.save_repo()

                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                time.sleep(1)
                self.driver.execute_script("arguments[0].click();", el)
                return True
        except Exception:
            pass
        return False

    def commit_all_changes(self):
        """
        FIX: Added missing method to interface with GitManager.
        Triggers automated Git flow after the test session.
        """
        if self.changed_locators:
            print(f"📦 Committing {len(self.changed_locators)} healed locators...")
            GitManager.handle_git_flow(self.changed_locators, self.failed_locators)
            # Reset session maps
            self.changed_locators = {}
            self.failed_locators = {}
        else:
            print("✅ No healed locators to commit this session.")

    def clean_xpath(self, raw):
        """Cleans AI output to ensure only a valid XPath string remains."""
        match = re.search(r"//[a-zA-Z0-9*].+", raw)
        if match:
            # Remove markdown backticks or trailing punctuation
            return match.group(0).strip().replace('`', '').replace("'", "'")
        return ""

    def highlight(self, el, color):
        """Visual feedback: Green for standard match, Blue for AI-healed match."""
        try:
            self.driver.execute_script(f"arguments[0].style.border='4px solid {color}';", el)
        except Exception:
            pass