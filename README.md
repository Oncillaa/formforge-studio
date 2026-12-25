![FormForge Studio — Oncilla Digital Archive, illustrative cover](docs/brand/cover.jpg)

# FormForge Studio

**[Open the app online →](https://oncillaa.github.io/apps/formforge-studio/)** · [Downloads](https://github.com/Oncillaa/formforge-studio/releases) · [All 15 portable tools](https://github.com/Oncillaa/oncilla-offline-studio/releases/tag/v1.1.0)

[Русский README](./README.ru.md) · [Getting started](#getting-started) · [MIT](./LICENSE)


**A visual drafting desk for forms.** Arrange the questions, configure the fields, try the validation, and share the mockup before building any backend. FormForge is deliberately **not a survey service or response collector**. It has no submission endpoint and never stores answers typed into the preview.

![Real Chromium screenshot showing fields, form preview and properties](./docs/desktop-en.png)

## What it does

- A library of **nine field types**: short text, email, phone, long text, number, date, dropdown, single choice and checkbox.
- Add, duplicate, delete and reorder fields with buttons or desktop drag-and-drop. Half-width and full-width placement; the same form stacks on narrow screens.
- Edit field labels, help, placeholder and required state. Configure relevant constraints: text length, number bounds and step, date range, choice options.
- Preview a real interactive form with desktop and phone-width modes. Valid edits appear immediately, but you can apply/discard the draft and undo/redo up to 25 project changes.
- Four form themes: Paper, Midnight, Fern and Linen. Editor interface in English and Russian; form language is independently configurable. Changing language does not translate your own text.
- **Two export formats:** structured project JSON for further editing; a self-contained HTML mockup for offline review.
- No account, external scripts, fonts, analytics or package dependencies.

<details><summary>Mobile layout · actual Chromium mobile screenshot</summary>

<p><img src="./docs/mobile-editor.png" width="330" alt="Mobile editor's property inspector with sticky navigation to structure and form preview"></p>
<p><img src="./docs/mobile.png" width="280" alt="Full mobile layout from the preview to the field library and inspector"></p>
</details>

## Getting started

Install **Node.js 20+**. From the repository directory:

```sh
npm start
```

Open [http://127.0.0.1:4174](http://127.0.0.1:4174). No `npm install` or build is required. The server serves only the application assets and binds to loopback.

1. Try the sample brief, or click the **+** button in Structure to start an empty form.
2. Select a component from the library. Choose a field in Structure, adjust its properties, and watch the live preview.
3. Apply the edit to add it to the history. Picking another field automatically commits valid edits; invalid drafts must be corrected or discarded.
4. Switch to the Form tab for title, description, language and theme. Use the preview toolbar to see how the layout changes.
5. Try fictional test values and click **Check fields**. Native browser validity catches required/malformed/out-of-range values. A preview update clears the test input.
6. Export a JSON project before closing the editor. Or export HTML to inspect/share the standalone mockup. Open a JSON file using Import to resume editing.

### Portable editor · one local HTML file

```sh
npm run portable
```

This reproducibly builds **`dist/FormForge.html`**, containing only the known editor modules, styles and original SVG icons. Open that file directly in a modern desktop browser to use the **entire editor** without Node.js, a server or a connection. Recipients need only the file, not the repository. Android file-preview apps vary; the hosted layout is also touch-friendly.

The portable editor is distinct from an **exported form mockup**, which only previews one configured form. Both are self-contained and use hash-identified fixed scripts with CSP network/submission restrictions. The build remains source-controlled in `tools/build-portable.mjs`; the generated dist file is excluded from Git by default.

The editor selects its initial interface language based on the browser locale (Russian when it begins with `ru`, English otherwise). Use EN/RU or append `?lang=ru` or `?lang=en` to the URL to choose. Form language controls built-in validation status and buttons; the browser's own native validation popups and date UI depend on browser/OS locale.

## Field constraints

| Type | Supported constraints |
| --- | --- |
| Text, email, phone, long text | Optional min/max UTF-16 length, placeholder, required |
| Number | Optional finite min/max between ±1,000,000,000; positive step or any |
| Date | Optional real ISO dates as min/max |
| Dropdown, single choice | 1–32 unique text options, required |
| Checkbox | Optional required checked state |

Native email input uses browser validity, not mailbox or domain verification. Phone is intentionally a text-style phone input; it does not claim to verify phone-number formats. Custom regular expressions, arbitrary script, file upload, rich text markup and password fields are not supported. 

## Export and privacy

JSON projects use schema `formforge.project.v1`, contain only the design (form title, description, language/theme and field configuration), and are capped at 256 KiB and 60 fields. Each field has a unique internal ID. Invalid or unknown project properties are rejected, including a submitted-answer property. The original source file is never overwritten.

HTML is a **standalone local mockup** with inline styles and a fixed validation/reset script. It has no actual form element, submit button, backend action, account, request handler or data storage. Its CSP prohibits connections and form actions and allows only the hash-identified validation script. All user labels, options and placeholders are escaped as text. You can open the exported HTML in a modern browser while disconnected. Native controls may retain values temporarily in the current page; never type real personal information into a mockup.

The editor operates in memory. There is no autosave, response database, cookie or tracking service. Hosted deployments request static app files from their host; imported projects and preview values never leave the browser. Downloading JSON/HTML intentionally saves a file to your device. **Preview values are not in either export.** Browser extensions, autofill and OS-level behavior are outside the app's control.

## Verification

```sh
npm test
```

Tests use the Node built-in runner (no dependencies), including the deterministic portable build and its script hash. To run real-browser acceptance tests, install Python Playwright and its Chromium, then:

```sh
python tests/browser_smoke.py --screenshots
```

Set `CHROMIUM_PATH` to an existing Chromium binary. The tests cover the editor on a nested static URL, live field edits, invalid constraints, reordering, undo/redo, actual file downloads, JSON re-import, escaped project strings, required/email/number/radio/checkbox validation, independently opening the actual exported HTML at `file://` while offline, and absence of preview answer data in exports. Browser QA also rebuilds the portable editor, opens it at `file://` on a 320 px touch viewport in both languages with the network disabled, imports a real JSON file, downloads both outputs, and opens and checks the exported nested HTML. Screenshots are taken from the running editor; mobile uses a 390 × 844 Chromium viewport, not a physical phone.

## Static deployment

Copy only these files and preserve relative paths:

```text
index.html
style.css
src/app.mjs
src/core.mjs
src/render.mjs
src/i18n.mjs
assets/favicon.svg
assets/icons.svg
```

All runtime references are relative, including the SVG sprite and ES modules. A static HTTPS site such as GitHub Pages works without a server API. The source editor uses HTTP(S) for ES modules; use `npm run portable` for a single-file local editor. The **exported form HTML** also opens as an ordinary local file.

[MIT license](./LICENSE) · Oncilla Lab
