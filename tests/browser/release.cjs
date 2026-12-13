const { chromium } = require("playwright-core");
const fs = require("node:fs");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 960 },
      deviceScaleFactor: 1,
    });
    page.setDefaultTimeout(120000);
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const button = (name) => page.getByRole("button", { name, exact: true });
    const library = () =>
      page
        .getByRole("navigation")
        .getByRole("button", { name: /Video library/ })
        .click();
    const upload = async (name, path) => {
      const promised = page.waitForEvent("filechooser");
      await button("Add video").click();
      await (
        await promised
      ).setFiles({
        name,
        mimeType: "video/mp4",
        buffer: path ? fs.readFileSync(path) : Buffer.from("invalid"),
      });
    };
    const close = async () => {
      await button("Close player").click();
      await page.getByRole("dialog").waitFor({ state: "hidden" });
    };
    const playback = async () => {
      await page.waitForFunction(() => {
        const v = document.querySelector("dialog video");
        return v && v.readyState >= 2 && !v.error;
      });
    };
    const select = async (mode, q) => {
      await button("Search moments").click();
      await button(mode).click();
      await page.getByRole("textbox", { name: mode + " description" }).fill(q);
      await button("Search").click();
      await page.getByRole("heading", { name: "Search results" }).waitFor();
    };
    const shot = async (name) => {
      if (process.argv.includes("--screenshots")) {
        await page.evaluate(() =>
          Promise.all(
            Array.from(document.images).map((i) => i.decode().catch(() => {})),
          ),
        );
        if (name === "sequence")
          await page
            .locator(".path")
            .first()
            .screenshot({ path: "docs/screenshots/sequence.png" });
        else
          await page.screenshot({ path: "docs/screenshots/" + name + ".png" });
      }
    };
    await page.goto("http://127.0.0.1:3000");
    await page.getByText("Your library is empty").waitFor();
    await page.keyboard.press("Tab");
    assert.equal(await page.locator(":focus").innerText(), "Skip to workspace");
    await page.keyboard.press("Enter");
    assert.equal(await page.locator(":focus").getAttribute("id"), "workspace");
    await upload("broken.mp4");
    await page.locator("main [role=alert]").waitFor();
    await upload(
      "Washington street lesson.mp4",
      ".cache/phase6a/heldout/lesson.mp4",
    );
    await page.getByRole("button", { name: "Retry On-screen Text" }).waitFor();
    fs.writeFileSync(
      process.env.TESSERACT_CMD,
      '@echo off\r\n"' + process.env.INFRAME_TEST_OCR + '" %*\r\n',
    );
    await button("Retry On-screen Text").click();
    await page.waitForFunction(
      () => document.querySelectorAll(".stage.ready").length === 4,
    );
    await select("Visual", "two people talking on a city sidewalk");
    await page.locator(".poster").first().waitFor();
    assert(
      (await page.locator(".card .caption strong").allTextContents()).every(
        (n) => n === "Washington street lesson.mp4",
      ),
    );
    await shot("search");
    await upload("Sunbird in Uttarakhand.mp4", ".cache/phase6a/sunbird.mp4");
    await upload("Doorway study.mp4", ".cache/phase6a/calibration/entry.mp4");
    await page.getByText("no audio", { exact: true }).first().waitFor();
    await page.waitForFunction(
      () =>
        !document.querySelector(
          ".stage.queued,.stage.processing,.stage.failed",
        ) && document.querySelectorAll(".stage").length === 12,
    );
    await page.getByLabel("Filter videos").fill("no-such-file");
    await page.getByText(/No filenames match/).waitFor();
    await page.getByLabel("Filter videos").fill("Sunbird");
    await page.getByLabel("Sort videos").selectOption("duration");
    await button("Play Sunbird in Uttarakhand.mp4").click();
    await playback();
    await page.keyboard.press("Escape");
    await page.getByRole("dialog").waitFor({ state: "hidden" });
    await page.getByLabel("Filter videos").fill("");
    console.log(
      "Verified empty library, invalid and valid upload, real OCR failure and retry, indexing, no audio, filter, sort, playback.",
    );
    await select("Visual", "two people talking on a city sidewalk");
    await page.locator(".poster").first().waitFor();
    await page.locator(".poster").first().click();
    await playback();
    await close();
    await select("Sound", "a bird singing");
    await page.locator(".card .poster").first().waitFor();
    await select("Speech", "introducing yourself");
    await page.locator(".card .poster").first().waitFor();
    await page.getByLabel("Exact phrase").check();
    await page
      .getByLabel("Speech description")
      .fill("never uttered phrase xzxz");
    await button("Search").click();
    await page.getByText(/No matches for/).waitFor();
    await select("On-screen Text", "nonsense zxzx");
    await page.getByText(/No matches for/).waitFor();
    await select("All", "birdsong");
    await page.locator(".card summary").first().click();
    await page.locator(".card .stamp").first().click();
    await playback();
    await close();
    await page.getByText("Search settings", { exact: true }).click();
    await page.getByLabel("Visual weight").fill("0.5");
    await page.getByLabel("Ranking").selectOption("learned");
    await button("Search").click();
    await page.locator(".card").first().waitFor();
    await page.getByLabel("Ranking").selectOption("rrf");
    await page.setViewportSize({ width: 390, height: 844 });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await library();
    await page.getByLabel("Sort videos").selectOption("name");
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page.setViewportSize({ width: 1440, height: 960 });
    console.log(
      "Verified five search modes, phrase miss, evidence playback, weights, ranking and mobile layout.",
    );
    await upload("Video captions.mp4", ".cache/wai-captions.mp4");
    await page.waitForFunction(
      () =>
        document.querySelectorAll(".stage").length === 16 &&
        !document.querySelector(
          ".stage.processing,.stage.queued,.stage.failed",
        ),
    );
    await button("Sequence").click();
    await page.getByLabel("Event modality 1").selectOption("phrase");
    await page.getByLabel("Event 1", { exact: true }).fill("accessible");
    await page.getByLabel("Event modality 2").selectOption("ocr");
    await page.getByLabel("Event 2", { exact: true }).fill("more information");
    await page.getByLabel("Maximum gap in seconds 1").fill("30");
    await button("Add event").click();
    await button("Remove event 3").click();
    await button("Find sequences").click();
    await page.locator(".timeline").first().waitFor();
    await page.locator(".track").nth(1).click();
    await playback();
    assert(await page.locator("video").evaluate((v) => v.currentTime >= 30));
    await close();
    await page
      .getByLabel("Describe a sequence")
      .fill(
        "Find hearing a shutter followed within 0.375 seconds by seeing a flash.",
      );
    await button("Interpret query").click();
    const raw = page.getByLabel("Review or edit the structured query");
    assert.match(await raw.inputValue(), /WITHIN 0\.375 SECONDS/);
    await raw.fill("invalid");
    await button("Find sequences").click();
    await page.locator("main [role=alert]").waitFor();
    await raw.fill('phrase:"zxzx" BEFORE ocr:"zzzz"');
    await button("Find sequences").click();
    await page.getByText(/no candidates/i).waitFor();
    await raw.fill('phrase:"learn English" BEFORE phrase:"I am Pete"');
    await button("Find sequences").click();
    await page.locator(".timeline").first().waitFor();
    await page.setViewportSize({ width: 390, height: 844 });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page.setViewportSize({ width: 1440, height: 960 });
    await shot("sequence");
    await button("Restore builder rows").click();
    await page.getByLabel("Event 1", { exact: true }).waitFor();
    await button("Ask a video").click();
    await page
      .getByLabel("Video", { exact: true })
      .selectOption({ label: "Video captions.mp4" });
    await page
      .getByLabel("Question", { exact: true })
      .fill("What do captions make accessible?");
    await button("Ask").click();
    await page.getByRole("heading", { name: "Grounded answer" }).waitFor();
    await page.locator(".answer .stamp").click();
    await playback();
    assert(await page.locator("video").evaluate((v) => v.currentTime >= 21));
    await close();
    await page
      .getByLabel("Question", { exact: true })
      .fill("What is the narrator's bank account number?");
    await button("Ask").click();
    await page
      .getByRole("heading", { name: "Insufficient evidence" })
      .waitFor();
    await page.setViewportSize({ width: 390, height: 844 });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page.route("**/videos", (route) => route.abort());
    await page.getByText("API offline", { exact: true }).waitFor();
    await page.unroute("**/videos");
    await page.getByText("Local workspace", { exact: true }).waitFor();
    assert.deepEqual(errors, []);
    console.log(
      "Verified builder, timeline seek, compilation, editing, parser error, no path, cited QA, abstention and offline recovery.",
    );
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
