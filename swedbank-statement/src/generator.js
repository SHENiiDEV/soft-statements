const fs = require('fs');
const path = require('path');
const os = require('os');
const { spawn } = require('child_process');
const handlebars = require('handlebars');
const { prepareStatementData } = require('./formatters');

/**
 * Compiles templates, renders HTML, and invokes wkhtmltopdf to produce a PDF statement.
 * @param {Object} rawData - Input transaction JSON
 * @param {string} outputPath - Target PDF path
 * @param {Object} [customOptions={}] - Optional wkhtmltopdf overrides
 * @returns {Promise<string>} - Resolves with outputPath
 */
async function generateStatementPdf(rawData, outputPath, customOptions = {}) {
  const rootDir = path.resolve(__dirname, '..');
  const templatesDir = path.join(rootDir, 'templates');
  const tempDir = fs.mkdtempSync(path.join(os.tmpdir(), 'swedbank-'));

  if (!fs.existsSync(tempDir)) {
    fs.mkdirSync(tempDir, { recursive: true });
  }

  // 1. Process and format JSON data
  const data = prepareStatementData(rawData);
  data.assetsDir = path.join(rootDir, 'assets');

  // Load SwedbankSans font base64
  const fontBase64Path = path.join(rootDir, 'assets', 'swedbanksans-base64.txt');
  if (fs.existsSync(fontBase64Path)) {
    data.swedbankFontBase64 = fs.readFileSync(fontBase64Path, 'utf8').trim();
  }

  // Load SwedbankSans-Regular font base64 (TrueType format for wkhtmltopdf)
  const fontRegularTtfPath = path.join(rootDir, 'assets', 'SwedbankSans-Regular.ttf');
  const fontRegularBase64Path = path.join(rootDir, 'assets', 'swedbanksans-regular-base64.txt');
  if (fs.existsSync(fontRegularTtfPath)) {
    data.swedbankRegularFontBase64 = fs.readFileSync(fontRegularTtfPath).toString('base64');
  } else if (fs.existsSync(fontRegularBase64Path)) {
    data.swedbankRegularFontBase64 = fs.readFileSync(fontRegularBase64Path, 'utf8').trim();
  }

  // Load SwedbankHeadline-Black font base64
  const fontHeadlineBase64Path = path.join(rootDir, 'assets', 'swedbankheadline-black-base64.txt');
  if (fs.existsSync(fontHeadlineBase64Path)) {
    data.swedbankHeadlineFontBase64 = fs.readFileSync(fontHeadlineBase64Path, 'utf8').trim();
  } else if (fs.existsSync(path.join(rootDir, 'assets', 'SwedbankHeadline-Black.ttf'))) {
    const fontBuf = fs.readFileSync(path.join(rootDir, 'assets', 'SwedbankHeadline-Black.ttf'));
    data.swedbankHeadlineFontBase64 = fontBuf.toString('base64');
  }

  // 2. Read templates
  const headerTplStr = fs.readFileSync(path.join(templatesDir, 'header.hbs'), 'utf8');
  const footerTplStr = fs.readFileSync(path.join(templatesDir, 'footer.hbs'), 'utf8');
  const mainTplStr = fs.readFileSync(path.join(templatesDir, 'main.hbs'), 'utf8');

  // 3. Compile dynamic header and footer
  const headerTpl = handlebars.compile(headerTplStr);
  const footerTpl = handlebars.compile(footerTplStr);
  const mainTpl = handlebars.compile(mainTplStr);

  const headerCompiledPath = path.join(tempDir, 'header_compiled.html');
  const footerCompiledPath = path.join(tempDir, 'footer_compiled.html');
  const mainCompiledPath = path.join(tempDir, 'main_compiled.html');

  fs.writeFileSync(headerCompiledPath, headerTpl(data));
  fs.writeFileSync(footerCompiledPath, footerTpl(data));

  // 4. Render main body HTML
  const mainHtml = mainTpl(data);
  fs.writeFileSync(mainCompiledPath, mainHtml);

  // 5. Ensure output directory exists
  const resolvedOutputPath = path.resolve(outputPath);
  const outputDir = path.dirname(resolvedOutputPath);
  if (!fs.existsSync(outputDir)) {
    fs.mkdirSync(outputDir, { recursive: true });
  }

  // 6. Build wkhtmltopdf arguments
  const marginTop = customOptions.marginTop || '42mm';
  const marginBottom = customOptions.marginBottom || '16mm';
  const marginLeft = customOptions.marginLeft || '14.1mm';
  const marginRight = customOptions.marginRight || '14.1mm';

  const args = [
    '--enable-local-file-access',
    '--disable-smart-shrinking',
    '--dpi', '72',
    '--page-size', 'A4',
    '--orientation', 'Portrait',
    '--margin-top', marginTop,
    '--margin-bottom', marginBottom,
    '--margin-left', marginLeft,
    '--margin-right', marginRight,
    '--header-html', `file://${headerCompiledPath}`,
    '--footer-html', `file://${footerCompiledPath}`,
    '--header-spacing', '0',
    '--footer-spacing', '3'
  ];

  // wkhtmltopdf input and output
  args.push(mainCompiledPath, resolvedOutputPath);

  const wkhtmltopdfBin = process.env.WKHTMLTOPDF_PATH || 'wkhtmltopdf';

  return new Promise((resolve, reject) => {
    const child = spawn(wkhtmltopdfBin, args);

    let stderr = '';
    child.stderr.on('data', (chunk) => {
      stderr += chunk.toString();
    });

    child.on('error', (err) => {
      reject(new Error(`Failed to start wkhtmltopdf: ${err.message}`));
    });

    child.on('close', (code) => {
      if (code === 0 && fs.existsSync(resolvedOutputPath)) {
        resolve(resolvedOutputPath);
      } else {
        reject(new Error(`wkhtmltopdf exited with code ${code}: ${stderr}`));
      }
    });
  }).finally(() => fs.rmSync(tempDir, { recursive: true, force: true }));
}

module.exports = {
  generateStatementPdf
};
