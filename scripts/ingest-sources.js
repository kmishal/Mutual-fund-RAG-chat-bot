import { runSourceIngestion } from "../src/ingestion/runIngestion.js";

const options = parseArgs(process.argv.slice(2));
const results = await runSourceIngestion(options);

for (const result of results) {
  if (result.ok) {
    console.log(`Parsed source for ${result.fundId}: ${result.outputPath}`);
  } else {
    console.error(`Failed to fetch ${result.fundId}: ${result.error}`);
  }
}

const failures = results.filter((result) => !result.ok);
if (failures.length > 0) {
  process.exitCode = 1;
}

function parseArgs(args) {
  const options = {};

  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index];
    const next = args[index + 1];

    if (arg === "--fund-id") {
      options.fundId = next;
      index += 1;
    } else if (arg === "--output-dir") {
      options.outputDir = next;
      index += 1;
    } else if (arg === "--timeout-ms") {
      options.timeoutMs = Number(next);
      index += 1;
    } else if (arg === "--retries") {
      options.retries = Number(next);
      index += 1;
    } else if (arg === "--metadata-path") {
      options.metadataPath = next;
      index += 1;
    }
  }

  return options;
}
