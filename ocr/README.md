# ocr/

The "Read from screenshot" control. The page loads these files only when someone first uses it.

| File | What | Source | Licence |
|---|---|---|---|
| `read.js` | Reads the stat lines and suggests a field for each; loads Tesseract | this project | as the project |
| `read.test.js` | Checks for the parser: `node ocr/read.test.js` | this project | as the project |
| `tesseract.min.js`, `worker.min.js` | Tesseract.js 7.0.0 | npm `tesseract.js@7.0.0` `dist/` | Apache-2.0 (`LICENSE-tesseract.js.md`) |
| `tesseract-core-simd-lstm.wasm.js` | Tesseract engine (SIMD, LSTM only) | npm `tesseract.js-core@7.0.0` | Apache-2.0 |
| `eng.traineddata.gz` | English model, `4.0.0_best_int` | npm `@tesseract.js-data/eng@1.0.0` | Apache-2.0 (tesseract-ocr/tessdata) |

The files are kept here, not loaded from a CDN, because the claude.ai artifact blocks downloads from other sites.
Only the SIMD engine is shipped (about 7 MB in all), so browsers older than Chrome 91, Firefox 89 or Safari 16.4 get an error.
