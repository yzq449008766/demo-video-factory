import fs from "fs";
import { Config } from "@remotion/cli/config";

const CHROME_CANDIDATES = [
  process.env.REMOTION_CHROME_EXECUTABLE || "",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/usr/bin/google-chrome",
].filter(Boolean);

for (const candidate of CHROME_CANDIDATES) {
  if (fs.existsSync(candidate)) {
    Config.setBrowserExecutable(candidate);
    break;
  }
}

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
Config.setConcurrency(4);
