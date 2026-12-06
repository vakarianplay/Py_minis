from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir="./teletype_session",
        headless=False
    )
    page = context.new_page()
    page.goto("https://teletype.in")
    print("Login to Teletype account")
    page.wait_for_timeout(60000) 
    context.close()
