// Zet de web-app klaar in dist/ voor de iOS-app (Capacitor kopieert dist/ daarna in het Xcode-project).
// Dezelfde bestanden als de site, zonder sw.js (de service worker draait alleen op https, niet in de app),
// en zonder tests.js en README.md (QA-2).
import { cpSync, mkdirSync, rmSync } from 'node:fs';

const FILES = ['index.html', 'app.css', 'app.js', 'manifest.json', 'icon.svg'];
rmSync('dist', { recursive: true, force: true });
mkdirSync('dist');
for (const f of FILES) cpSync(f, `dist/${f}`);
console.log(`dist/: ${FILES.join(', ')}`);
