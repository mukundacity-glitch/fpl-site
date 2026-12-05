# Redesigned site integration

This integration preserves main's canonical FDR/data refresh workflow and the review branch's HTML and assets. Vercel rebuilds the public dataset from the committed current inputs, validates canonical fixture rows using site_fdr.py, labels fallback rows, and uses the existing review projection formula. It does not claim parity with the standalone Python optimiser. The Vercel manager route adapts the previous Cloudflare function. Only dist/ is served as static output. Preview first; production promotion requires live validation.
