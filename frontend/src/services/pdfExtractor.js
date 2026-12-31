import * as pdfjsLib from 'pdfjs-dist';
import workerSrc from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

pdfjsLib.GlobalWorkerOptions.workerSrc = workerSrc;

/**
 * Extract plain text from all pages of a PDF File using PDF.js,
 * preserving line breaks and `--- Page N ---` boundaries.
 */
export async function extractPdfTextWithPdfJs(file) {
  const arrayBuffer = await file.arrayBuffer();
  const loadingTask = pdfjsLib.getDocument({ data: arrayBuffer });
  const pdf = await loadingTask.promise;

  const pageTexts = [];
  for (let i = 1; i <= pdf.numPages; i += 1) {
    const page = await pdf.getPage(i);
    const content = await page.getTextContent();
    let lines = [];
    let currentLine = [];
    let lastY = null;

    for (const item of content.items) {
      const str = item.str || '';
      const y = item.transform?.[5];
      if (lastY !== null && y !== undefined && Math.abs(y - lastY) > 4) {
        if (currentLine.length > 0) {
          lines.push(currentLine.join(' ').trim());
          currentLine = [];
        }
      }
      if (str.trim()) {
        currentLine.push(str.trim());
      }
      if (item.hasEOL && currentLine.length > 0) {
        lines.push(currentLine.join(' ').trim());
        currentLine = [];
      }
      if (y !== undefined) {
        lastY = y;
      }
    }
    if (currentLine.length > 0) {
      lines.push(currentLine.join(' ').trim());
    }

    const pageBody = lines.filter(Boolean).join('\n').trim();
    if (pageBody) {
      pageTexts.push(`--- Page ${i} ---\n${pageBody}`);
    }
  }

  return {
    text: pageTexts.join('\n\n').trim(),
    numPages: pdf.numPages,
  };
}
