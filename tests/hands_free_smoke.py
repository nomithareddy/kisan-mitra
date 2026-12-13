"""A conversation must listen again after each spoken reply with no extra tap."""
import os

from playwright.sync_api import expect, sync_playwright

from pwa_smoke import BASE, REPLY_VOICE_STUB

TURNS = """
window.handsFreeInputs = ["My rice leaves have brown spots", "Three days", "Stop listening. Stop listening."];
window.handsFreeStarts = 0;
window.webkitSpeechRecognition = undefined;
window.SpeechRecognition = class {
  start() {
    window.handsFreeStarts++;
    this.onstart();
    this.timer = setTimeout(() => {
      const transcript = window.handsFreeInputs.shift();
      const result = [{transcript}];
      result.isFinal = true;
      this.onresult({resultIndex: 0, results: [result]});
      this.onend();
    }, 100);
  }
  stop() { this.abort(); }
  abort() { clearTimeout(this.timer); this.onend?.(); }
};
"""


def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("CHROME_CHANNEL", "chrome"))
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page.add_init_script(REPLY_VOICE_STUB + TURNS)
        page.goto(BASE)
        page.locator('[data-view="doctor"]').click()
        page.locator('[data-action="handsfree"]:visible').click()
        messages = page.locator(".assistant-message")
        expect(messages).to_have_count(2)
        expect(messages.first).to_contain_text("How many days")
        expect(messages.last).to_contain_text("blast")
        expect(page.locator('[data-action="handsfree"]:visible')).to_have_attribute("aria-pressed", "false")
        assert page.evaluate("window.handsFreeStarts") == 3
        assert page.evaluate("window.handsFreeInputs.length") == 0
        browser.close()
    print("One tap, two spoken Crop Doctor turns, and voice stop passed.")


if __name__ == "__main__":
    run()
