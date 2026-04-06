import subprocess
import time
import os

class GitManager:
    # Flat path for the Python project structure
    repo_path = "locators.json"

    @staticmethod
    def handle_git_flow(changed_locators, failed_locators):
        """
        Git Automation Service: Branch, Add, Commit, Push - for multiple locators.
        """
        if not changed_locators:
            print("✅ No successful heals to commit. Skipping Git flow.")
            return

        try:
            # Generate unique branch name using timestamp
            timestamp = int(time.time())
            branch_name = f"fix/heal-multiple-locators-{timestamp}"
            print(f"🚀 [GIT] Initiating automated PR flow for branch: {branch_name}")

            # 1. Create and switch to new branch
            GitManager._execute_git_command(["git", "checkout", "-b", branch_name])
            
            # 2. Add the JSON repository file
            GitManager._execute_git_command(["git", "add", GitManager.repo_path])

            # 3. Construct the Commit Message
            healed_count = len(changed_locators)
            failed_count = len(failed_locators)
            
            # Get up to 3 keys for the summary
            keys = list(changed_locators.keys())
            summary_keys = ", ".join(keys[:3])
            
            commit_msg = f"AI Self-Healing: {healed_count} healed, {failed_count} failed - {summary_keys}"
            if healed_count > 3:
                commit_msg += f" and {healed_count - 3} more"

            # 4. Commit changes
            GitManager._execute_git_command(["git", "commit", "-m", commit_msg])
            
            # 5. Push to origin
            GitManager._execute_git_command(["git", "push", "origin", branch_name])

            print(f"✅ [GIT] Successfully pushed. Healed: {healed_count}, Failed: {failed_count}.")
            print(f"🔗 Raise PR from branch: {branch_name}")

        except Exception as e:
            print(f"❌ [GIT] Error: {e}")

    @staticmethod
    def _execute_git_command(command_list):
        """
        Helper to execute shell commands and print logs.
        """
        # shell=True is avoided for security; passing list directly to subprocess
        process = subprocess.Popen(
            command_list, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.STDOUT, 
            text=True
        )

        for line in process.stdout:
            print(f" [GIT LOG]: {line.strip()}")
        
        process.wait()
        if process.returncode != 0:
            raise Exception(f"Command {' '.join(command_list)} failed with exit code {process.returncode}")