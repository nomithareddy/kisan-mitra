"""Drive the mobile UI with WAVs at the microphone boundary, using live app endpoints."""
import base64
import io
import os
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("KISAN_URL", "http://localhost:3000")
MIC_FIXTURES = """
(() => {
  let count = 0;
  Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
    value: async () => {
      const fixture = window.testSpeech[count];
      if (!fixture) throw new Error("No test microphone fixture");
      const context = new AudioContext();
      await context.resume();
      const input = Uint8Array.from(atob(fixture), char => char.charCodeAt(0));
      const buffer = await context.decodeAudioData(input.buffer);
      const dest = context.createMediaStreamDestination();
      const source = context.createBufferSource();
      source.buffer = buffer;
      source.connect(dest);
      source.onended = () => {
        document.documentElement.dataset.fixtureEnded = String(++count);
        setTimeout(() => context.close(), 2000);
      };
      source.start(context.currentTime + 0.2);
      return dest.stream;
    }
  });
})()
"""


def run(directory):
    import json

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.environ.get("CHROME_CHANNEL", "chrome"))
        for language, expected in (("en", "blast"), ("te", "అగ్గి తెగులు"), ("hi", "ब्लास्ट")):
            context = browser.new_context(viewport={"width": 390, "height": 844},
                                          is_mobile=True, has_touch=True)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            fixtures = [base64.b64encode((directory / f"{language}-{i}.wav").read_bytes()).decode()
                        for i in range(2)]
            page.add_init_script("window.testSpeech = " + json.dumps(fixtures) + ";\n" + MIC_FIXTURES)
            page.add_init_script(f"localStorage.setItem('km-language', {json.dumps(language)});")
            page.goto(BASE)
            page.locator('[data-view="doctor"]').click()
            expect(page.locator("html")).to_have_attribute("lang", language)
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            microphone = page.locator('[data-action="mic"]:visible')
            for n in (1, 2):
                with page.expect_response(lambda response: "/api/speech/transcribe?" in response.url,
                                          timeout=95_000) as transcription:
                    microphone.click()
                    expect(microphone).to_have_attribute("aria-pressed", "true")
                    page.locator(f'html[data-fixture-ended="{n}"]').wait_for(state="attached", timeout=15_000)
                assert transcription.value.ok and transcription.value.json()["text"]
                expect(page.locator(".assistant-message")).to_have_count(n, timeout=10_000)
                expect(page.locator("[data-stop]:visible")).to_be_visible(timeout=12_000)
            expect(page.locator(".assistant-message").last).to_contain_text(expected)

            if language == "en":
                image = io.BytesIO()
                Image.new("RGB", (160, 120), "#d5b329").save(image, "PNG")
                page.locator('[data-action="camera"]:visible').click()
                page.locator("#pick-file").set_input_files({
                    "name": "test-leaf.png", "mimeType": "image/png", "buffer": image.getvalue(),
                })
                expect(page.locator(".user-message img")).to_be_visible(timeout=10_000)
                expect(page.locator(".assistant-message").last).to_contain_text("100 percent")
            page.locator('.topbar [data-action="home"]').click()
            page.locator('[data-view="history"]').click()
            page.locator(".history-row").first.click()
            expect(page.locator(".assistant-message").nth(1)).to_contain_text(expected)
            assert not errors, errors
            print(f"{language}: mobile microphone capture, audio playback, follow-up and history passed", flush=True)
            context.close()
        browser.close()


def run_camera():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel=os.environ.get("CHROME_CHANNEL", "chrome"),
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
        )
        context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = context.new_page()
        page.goto(BASE)
        page.get_by_role("button", name="Crop Doctor", exact=True).click()
        camera = page.get_by_role("button", name="Show your crop", exact=True).first
        dialog = page.get_by_role("dialog")

        camera.click()
        dialog.get_by_role("button", name="Take a photo", exact=True).click()
        shutter = dialog.get_by_role("button", name="Capture photo", exact=True)
        expect(shutter).to_be_enabled()
        track = dialog.locator("video").evaluate_handle("(video) => video.srcObject.getVideoTracks()[0]")
        assert track.evaluate("(track) => track.readyState") == "live"
        dialog.get_by_role("button", name="Close", exact=True).click()
        assert track.evaluate("(track) => track.readyState") == "ended"

        camera.click()
        dialog.get_by_role("button", name="Take a photo", exact=True).click()
        expect(shutter).to_be_enabled()
        with page.expect_response(lambda response: "/media?" in response.url) as upload:
            shutter.click()
        assert upload.value.ok, upload.value.text()
        expect(page.locator(".user-message img")).to_be_visible()
        expect(dialog).to_be_hidden()
        context.close()

        page = browser.new_page()
        page.add_init_script("""
            navigator.mediaDevices.getUserMedia = async () => {
              throw new DOMException("Camera access denied for this test", "NotAllowedError");
            };
        """)
        page.goto(BASE)
        page.get_by_role("button", name="Crop Doctor", exact=True).click()
        page.get_by_role("button", name="Show your crop", exact=True).first.click()
        dialog = page.get_by_role("dialog")
        dialog.get_by_role("button", name="Take a photo", exact=True).click()
        expect(dialog.get_by_role("alert")).to_contain_text("Allow camera access")
        with page.expect_file_chooser() as picker:
            dialog.get_by_role("button", name="Use device camera", exact=True).click()
        assert picker.value.element.get_attribute("capture") == "environment"
        image = io.BytesIO()
        Image.new("RGB", (160, 120), "#d5b329").save(image, "PNG")
        with page.expect_response(lambda response: "/media?" in response.url) as upload:
            picker.value.set_files({"name": "leaf.png", "mimeType": "image/png", "buffer": image.getvalue()})
        assert upload.value.ok, upload.value.text()
        expect(page.locator(".user-message img")).to_be_visible()
        browser.close()
    print("Camera preview, capture, upload, close cleanup and permission fallback passed.", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--camera"]:
        run_camera()
    else:
        run(Path(sys.argv[1]))
