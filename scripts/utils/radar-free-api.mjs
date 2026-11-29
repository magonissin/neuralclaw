import fs from 'fs';
import path from 'path';

const REPO_URL = "https://raw.githubusercontent.com/cheahjs/free-llm-api-resources/refs/heads/main/README.md";
const LOG_DIR = "d:/neuralclaw/logs";
const LOG_FILE = path.join(LOG_DIR, "radar-intelligence.log");

async function scan() {
    console.log("📡 Starting Free AI Radar Scan (Native Fetch)...");

    if (!fs.existsSync(LOG_DIR)) fs.mkdirSync(LOG_DIR, { recursive: true });

    try {
        const response = await fetch(REPO_URL);
        const content = await response.text();

        // Regex for openrouter free models
        const regex = /openrouter\.ai\/(.*?)\:free/g;
        let match;
        const models = new Set();

        while ((match = regex.exec(content)) !== null) {
            models.add(match[1] + ":free");
        }

        console.log(`✅ Found ${models.size} Free Model Endpoints:`);
        const modelList = Array.from(models);
        modelList.forEach(m => console.log(` - ${m}`));

        const timestamp = new Date().toISOString();
        const logEntry = `[${timestamp}] Found ${models.size} free models. Primary: ${modelList[0] || 'None'}\n`;
        fs.appendFileSync(LOG_FILE, logEntry);

    } catch (error) {
        console.error("❌ Failed to reach intelligence source:", error.message);
    }
}

scan();
