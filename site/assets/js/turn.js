/* OpenEXA: the page turn's opt-in is in force before the first frame (rooms run, integrate, 18 Dec 2026).
   The first deferred script of every page, in <head> after the stylesheets, with blocking="render": the browser runs it
   once the HTML is parsed and the sheets have loaded, and draws no frame before it has. Reading a computed style here
   makes the browser take the sheets in, site.css's @view-transition { navigation: auto } included. Without it, when a
   page's stylesheets arrived after its HTML had been parsed and the first frame came before the deferred scripts, Chromium
   (151) resolved the arriving page turn from the style it had before the sheets came, found no opt-in and skipped the
   turn (a turn from Proof: 3 to 8 of 50 skipped in a headless browser).
   Deferred, not a classic script: a classic one in <head> made the sheets load before <body> was parsed, so the first
   frame could come before the deferred scripts that must run before it (afterpaint.js's footer fold: Trust reloaded at
   its foot moved). The deferred scripts after this one run in the same task when they are ready. */
getComputedStyle(document.documentElement).getPropertyValue('view-transition-name');
