import os
import subprocess
import uuid
import glob
import platform
from flask import Flask, request, render_template, send_file, flash, redirect, url_for
from werkzeug.utils import secure_filename
from PIL import Image
import tempfile
import shutil

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'  # Change this to a random secret key

# Configuration
UPLOAD_FOLDER = 'uploads'
COMPRESSED_FOLDER = 'compressed'
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff'}

# Create directories if they don't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(COMPRESSED_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['COMPRESSED_FOLDER'] = COMPRESSED_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE


def allowed_file(filename):
    return '.' in filename and \
        filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_file_size(file_path):
    """Get file size in MB"""
    return round(os.path.getsize(file_path) / (1024 * 1024), 2)


def find_ghostscript_executable():
    """Find Ghostscript executable on different platforms"""
    import platform
    import glob

    system = platform.system().lower()

    # Common Ghostscript executable names
    if system == 'windows':
        # Try common Windows paths
        possible_paths = [
            'gswin64c.exe',
            'gswin32c.exe',
            'gs.exe',
            r'C:\Program Files\gs\gs*\bin\gswin64c.exe',
            r'C:\Program Files\gs\gs*\bin\gswin32c.exe',
            r'C:\Program Files (x86)\gs\gs*\bin\gswin32c.exe',
        ]

        # Check if gs is in PATH
        try:
            result = subprocess.run(['where', 'gswin64c'], capture_output=True)
            if result.returncode == 0:
                return 'gswin64c'
            result = subprocess.run(['where', 'gswin32c'], capture_output=True)
            if result.returncode == 0:
                return 'gswin32c'
            result = subprocess.run(['where', 'gs'], capture_output=True)
            if result.returncode == 0:
                return 'gs'
        except:
            pass

        # Check common installation paths
        for path_pattern in possible_paths[3:]:  # Skip the simple names
            matches = glob.glob(path_pattern)
            if matches:
                return matches[0]

        return None
    else:
        # Linux/Mac
        return 'gs'


def compress_pdf_with_ghostscript(input_path, output_path, quality='ebook'):
    """
    Compress PDF using Ghostscript with aggressive settings
    Quality options: screen, ebook, printer, prepress
    """
    try:
        # Find Ghostscript executable
        gs_executable = find_ghostscript_executable()

        if not gs_executable:
            return False, "Ghostscript not found. Please install Ghostscript and add it to PATH."

        print(f"Using Ghostscript: {gs_executable}")

        # More aggressive compression settings based on quality level
        if quality == 'screen':  # Maximum compression (lowest quality)
            cmd = [
                gs_executable,
                '-sDEVICE=pdfwrite',
                '-dCompatibilityLevel=1.4',
                '-dPDFSETTINGS=/screen',
                '-dNOPAUSE',
                '-dQUIET',
                '-dBATCH',
                '-dSAFER',
                '-dDownsampleColorImages=true',
                '-dDownsampleGrayImages=true',
                '-dDownsampleMonoImages=true',
                '-dColorImageResolution=72',
                '-dGrayImageResolution=72',
                '-dMonoImageResolution=300',
                '-dColorImageDownsampleType=/Bicubic',
                '-dGrayImageDownsampleType=/Bicubic',
                '-dMonoImageDownsampleType=/Bicubic',
                '-dCompressPages=true',
                '-dUseFlateCompression=true',
                '-dOptimize=true',
                '-dEmbedAllFonts=true',
                '-dSubsetFonts=true',
                '-dAutoRotatePages=/None',
                f'-sOutputFile={output_path}',
                input_path
            ]
        elif quality == 'ebook':  # Medium compression
            cmd = [
                gs_executable,
                '-sDEVICE=pdfwrite',
                '-dCompatibilityLevel=1.4',
                '-dPDFSETTINGS=/ebook',
                '-dNOPAUSE',
                '-dQUIET',
                '-dBATCH',
                '-dSAFER',
                '-dDownsampleColorImages=true',
                '-dDownsampleGrayImages=true',
                '-dDownsampleMonoImages=true',
                '-dColorImageResolution=150',
                '-dGrayImageResolution=150',
                '-dMonoImageResolution=300',
                '-dColorImageDownsampleType=/Bicubic',
                '-dGrayImageDownsampleType=/Bicubic',
                '-dCompressPages=true',
                '-dUseFlateCompression=true',
                '-dOptimize=true',
                '-dEmbedAllFonts=true',
                '-dSubsetFonts=true',
                f'-sOutputFile={output_path}',
                input_path
            ]
        else:  # printer quality - lighter compression
            cmd = [
                gs_executable,
                '-sDEVICE=pdfwrite',
                '-dCompatibilityLevel=1.4',
                '-dPDFSETTINGS=/printer',
                '-dNOPAUSE',
                '-dQUIET',
                '-dBATCH',
                '-dSAFER',
                '-dCompressPages=true',
                '-dUseFlateCompression=true',
                '-dOptimize=true',
                '-dEmbedAllFonts=true',
                '-dSubsetFonts=true',
                f'-sOutputFile={output_path}',
                input_path
            ]

        print(f"Running command: {' '.join(cmd[:10])}...")  # Show first 10 args
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if result.returncode == 0:
            if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                return True, "PDF compressed successfully"
            else:
                return False, "Output file was not created or is empty"
        else:
            error_msg = result.stderr.strip() if result.stderr else "Unknown error"
            print(f"Ghostscript stderr: {error_msg}")
            return False, f"Ghostscript error: {error_msg}"

    except subprocess.TimeoutExpired:
        return False, "Compression timeout - file too large (try a smaller file)"
    except FileNotFoundError as e:
        return False, f"Ghostscript executable not found: {str(e)}"
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"


def compress_pdf_ultra_aggressive(input_path, output_path):
    """
    Ultra-aggressive PDF compression for stubborn files
    """
    try:
        gs_executable = find_ghostscript_executable()
        if not gs_executable:
            return False, "Ghostscript not found"

        # Ultra-aggressive compression settings
        cmd = [
            gs_executable,
            '-sDEVICE=pdfwrite',
            '-dCompatibilityLevel=1.4',
            '-dPDFSETTINGS=/screen',  # Most aggressive preset
            '-dNOPAUSE',
            '-dQUIET',
            '-dBATCH',
            '-dSAFER',

            # Image compression settings (very aggressive)
            '-dDownsampleColorImages=true',
            '-dDownsampleGrayImages=true',
            '-dDownsampleMonoImages=true',
            '-dColorImageResolution=50',  # Very low resolution
            '-dGrayImageResolution=50',  # Very low resolution
            '-dMonoImageResolution=150',  # Reduced mono resolution
            '-dColorImageDownsampleType=/Bicubic',
            '-dGrayImageDownsampleType=/Bicubic',
            '-dMonoImageDownsampleType=/Bicubic',

            # Additional compression options
            '-dCompressPages=true',
            '-dUseFlateCompression=true',
            '-dOptimize=true',
            '-dCreateJobTicket=false',
            '-dPreserveEPSInfo=false',
            '-dPreserveOPIComments=false',
            '-dPreserveOverprintSettings=false',
            '-dUCRandBGInfo=/Remove',

            # Font handling
            '-dEmbedAllFonts=false',  # Don't embed fonts (saves space)
            '-dSubsetFonts=true',
            '-dMaxSubsetPct=100',

            # Quality settings (lower = more compression)
            '-dEncodeColorImages=true',
            '-dEncodeGrayImages=true',
            '-dEncodeMonoImages=true',
            '-dColorImageFilter=/DCTEncode',  # JPEG compression
            '-dGrayImageFilter=/DCTEncode',  # JPEG compression
            '-dMonoImageFilter=/CCITTFaxEncode',

            # JPEG quality (0-100, lower = more compression)
            '-dJPEGQ=30',  # Very low JPEG quality
            '-dQFactor=0.4',  # Additional quality reduction

            f'-sOutputFile={output_path}',
            input_path
        ]

        print("Trying ultra-aggressive compression...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if result.returncode == 0 and os.path.exists(output_path):
            return True, "Ultra-aggressive compression applied"
        else:
            return False, f"Ultra compression failed: {result.stderr}"

    except Exception as e:
        return False, f"Ultra compression error: {str(e)}"


def compress_pdf_with_imagemagick_fallback(input_path, output_path):
    """
    Fallback method: Convert PDF to images and back (maximum compression)
    """
    try:
        from pdf2image import convert_from_path
        from PIL import Image
        import tempfile
        import os

        # Convert PDF to images
        print("Converting PDF to images for maximum compression...")
        pages = convert_from_path(input_path, dpi=100)  # Low DPI for smaller size

        # Create temporary directory
        with tempfile.TemporaryDirectory() as temp_dir:
            image_paths = []

            # Save each page as compressed JPEG
            for i, page in enumerate(pages):
                img_path = os.path.join(temp_dir, f'page_{i:03d}.jpg')
                # Convert to RGB and save with low quality
                if page.mode != 'RGB':
                    page = page.convert('RGB')
                page.save(img_path, 'JPEG', quality=40, optimize=True)
                image_paths.append(img_path)

            # Convert images back to PDF
            if image_paths:
                images = [Image.open(img_path) for img_path in image_paths]
                if images:
                    # Save as PDF with compression
                    images[0].save(output_path, 'PDF',
                                   resolution=100.0,
                                   save_all=True,
                                   append_images=images[1:] if len(images) > 1 else [],
                                   optimize=True,
                                   quality=40)

                    # Clean up
                    for img in images:
                        img.close()

                    return True, "PDF compressed via image conversion"

        return False, "Image conversion method failed"

    except ImportError:
        return False, "pdf2image not available (pip install pdf2image)"
    except Exception as e:
        return False, f"Image conversion error: {str(e)}"


def compress_pdf_advanced(input_path, output_path, target_compression=50):
    """
    Enhanced PDF compression with multiple strategies
    """
    original_size = os.path.getsize(input_path)

    # Strategy 1: Try ultra-aggressive Ghostscript first
    print("Strategy 1: Ultra-aggressive Ghostscript compression")
    success, message = compress_pdf_ultra_aggressive(input_path, output_path)

    if success and os.path.exists(output_path):
        compressed_size = os.path.getsize(output_path)
        compression_ratio = (compressed_size / original_size) * 100

        if compression_ratio < target_compression:
            return True, f"Achieved {100 - compression_ratio:.1f}% size reduction"

    # Strategy 2: Try standard compression with different settings
    print("Strategy 2: Standard compression with custom settings")
    compression_levels = [
        ('screen', 50, 30),  # quality, color_dpi, jpeg_quality
        ('screen', 72, 25),
        ('ebook', 100, 35),
    ]

    best_result = None
    best_compression = 100  # Start with no compression

    for quality, dpi, jpeg_q in compression_levels:
        temp_output = f"{output_path}.temp_{quality}"

        try:
            gs_executable = find_ghostscript_executable()
            if not gs_executable:
                continue

            cmd = [
                gs_executable,
                '-sDEVICE=pdfwrite',
                '-dCompatibilityLevel=1.4',
                f'-dPDFSETTINGS=/{quality}',
                '-dNOPAUSE', '-dQUIET', '-dBATCH', '-dSAFER',
                '-dDownsampleColorImages=true',
                '-dDownsampleGrayImages=true',
                f'-dColorImageResolution={dpi}',
                f'-dGrayImageResolution={dpi}',
                '-dCompressPages=true',
                '-dUseFlateCompression=true',
                '-dOptimize=true',
                '-dEmbedAllFonts=false',  # Don't embed fonts
                f'-dJPEGQ={jpeg_q}',  # Low JPEG quality
                f'-sOutputFile={temp_output}',
                input_path
            ]

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

            if result.returncode == 0 and os.path.exists(temp_output):
                temp_size = os.path.getsize(temp_output)
                temp_compression = (temp_size / original_size) * 100

                if temp_compression < best_compression:
                    if best_result and os.path.exists(best_result):
                        os.remove(best_result)
                    best_result = temp_output
                    best_compression = temp_compression
                else:
                    os.remove(temp_output)
            else:
                if os.path.exists(temp_output):
                    os.remove(temp_output)

        except Exception:
            if os.path.exists(temp_output):
                os.remove(temp_output)
            continue

    # Use best result if we found one
    if best_result and best_compression < 95:  # At least 5% compression
        shutil.move(best_result, output_path)
        return True, f"Achieved {100 - best_compression:.1f}% size reduction"

    # Strategy 3: Last resort - image conversion (if pdf2image is available)
    print("Strategy 3: Image conversion method (last resort)")
    success, message = compress_pdf_with_imagemagick_fallback(input_path, output_path)

    if success:
        return True, message

    # If all else fails, just copy with basic compression
    try:
        gs_executable = find_ghostscript_executable()
        cmd = [gs_executable, '-sDEVICE=pdfwrite', '-dCompatibilityLevel=1.4',
               '-dPDFSETTINGS=/screen', '-dNOPAUSE', '-dQUIET', '-dBATCH',
               f'-sOutputFile={output_path}', input_path]

        subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if os.path.exists(output_path):
            return True, "Basic compression applied (file may not compress further)"
    except:
        pass

    return False, "Could not compress PDF - file may already be optimized"


def compress_image(input_path, output_path, quality=85):
    """Compress image using PIL"""
    try:
        with Image.open(input_path) as img:
            # Convert RGBA to RGB if necessary
            if img.mode == 'RGBA':
                background = Image.new('RGB', img.size, (255, 255, 255))
                background.paste(img, mask=img.split()[-1])
                img = background
            elif img.mode not in ['RGB', 'L']:
                img = img.convert('RGB')

            # Save with compression
            img.save(output_path, optimize=True, quality=quality)

        return True, "Image compressed successfully"
    except Exception as e:
        return False, f"Image compression error: {str(e)}"


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/compress', methods=['POST'])
def compress_file():
    if 'file' not in request.files:
        flash('No file selected')
        return redirect(request.url)

    file = request.files['file']
    compression_type = request.form.get('compression_type', 'medium')

    if file.filename == '':
        flash('No file selected')
        return redirect(request.url)

    if file and allowed_file(file.filename):
        # Generate unique filename for processing but keep original name for output
        original_filename = secure_filename(file.filename)
        file_extension = original_filename.rsplit('.', 1)[1].lower()
        unique_temp_name = f"{uuid.uuid4().hex}_{original_filename}"

        # Save uploaded file with temporary unique name
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_temp_name)
        file.save(input_path)

        # Get original file size
        original_size = get_file_size(input_path)

        # Generate output filename - keep original name
        output_filename = original_filename
        output_path = os.path.join(app.config['COMPRESSED_FOLDER'], output_filename)

        # Compress based on file type
        if file_extension == 'pdf':
            # Map compression types to target compression ratios and quality
            if compression_type == 'low':
                # Try advanced compression first for maximum reduction
                success, message = compress_pdf_advanced(input_path, output_path, target_compression=30)
                if not success:
                    # Fallback to aggressive ghostscript
                    success, message = compress_pdf_with_ghostscript(input_path, output_path, 'screen')
            elif compression_type == 'medium':
                # Try to achieve ~50% compression
                success, message = compress_pdf_advanced(input_path, output_path, target_compression=50)
                if not success:
                    success, message = compress_pdf_with_ghostscript(input_path, output_path, 'ebook')
            else:  # high quality
                success, message = compress_pdf_with_ghostscript(input_path, output_path, 'printer')
        else:
            # Set image quality based on compression type
            quality_map = {
                'low': 45,  # More aggressive compression
                'medium': 65,  # Moderate compression
                'high': 85  # Light compression
            }
            img_quality = quality_map.get(compression_type, 65)
            success, message = compress_image(input_path, output_path, img_quality)

        # Clean up input file
        try:
            os.remove(input_path)
        except:
            pass

        if success:
            compressed_size = get_file_size(output_path)

            # Handle edge case where compressed file might be larger
            if compressed_size >= original_size:
                compression_ratio = 0
                message += " (File could not be compressed further)"
            else:
                compression_ratio = round(((original_size - compressed_size) / original_size) * 100, 1)

            return render_template('result.html',
                                   filename=output_filename,
                                   original_size=original_size,
                                   compressed_size=compressed_size,
                                   compression_ratio=compression_ratio,
                                   message=message)
        else:
            flash(f'Compression failed: {message}')
            return redirect(url_for('index'))
    else:
        flash('File type not supported. Please upload PDF, JPG, PNG, GIF, BMP, or TIFF files.')
        return redirect(url_for('index'))


@app.route('/download/<filename>')
def download_file(filename):
    file_path = os.path.join(app.config['COMPRESSED_FOLDER'], filename)
    if os.path.exists(file_path):
        return send_file(file_path, as_attachment=True, download_name=filename)
    else:
        flash('File not found')
        return redirect(url_for('index'))


@app.route('/debug-pdf')
def debug_pdf():
    """Debug route to test PDF compression settings"""
    return """
    <h2>🔧 PDF Compression Debug</h2>
    <p>Upload a test PDF to see detailed compression analysis:</p>

    <form method="POST" action="/debug-compress" enctype="multipart/form-data">
        <input type="file" name="file" accept=".pdf" required><br><br>
        <button type="submit">Analyze PDF Compression</button>
    </form>

    <p><a href="/">← Back to main page</a></p>
    """


@app.route('/debug-compress', methods=['POST'])
def debug_compress():
    """Debug compression with detailed output"""
    if 'file' not in request.files:
        return "No file uploaded"

    file = request.files['file']
    if not file.filename.lower().endswith('.pdf'):
        return "Please upload a PDF file"

    # Save file temporarily
    temp_input = os.path.join(UPLOAD_FOLDER, f"debug_{uuid.uuid4().hex}.pdf")
    file.save(temp_input)

    original_size = os.path.getsize(temp_input)

    results = []

    # Test different compression methods
    methods = [
        ("Ultra Aggressive", lambda: compress_pdf_ultra_aggressive(temp_input, temp_input + ".ultra")),
        ("Standard Screen", lambda: compress_pdf_with_ghostscript(temp_input, temp_input + ".screen", "screen")),
        ("Standard Ebook", lambda: compress_pdf_with_ghostscript(temp_input, temp_input + ".ebook", "ebook")),
    ]

    for method_name, method_func in methods:
        try:
            success, message = method_func()
            output_file = temp_input + "." + method_name.lower().replace(" ", "")

            if success and os.path.exists(output_file):
                compressed_size = os.path.getsize(output_file)
                ratio = (compressed_size / original_size) * 100
                reduction = 100 - ratio

                results.append(f"""
                <tr>
                    <td>{method_name}</td>
                    <td>{original_size // 1024} KB</td>
                    <td>{compressed_size // 1024} KB</td>
                    <td>{ratio:.1f}%</td>
                    <td>{reduction:.1f}%</td>
                    <td style="color: green;">✅ {message}</td>
                </tr>
                """)

                # Cleanup
                os.remove(output_file)
            else:
                results.append(f"""
                <tr>
                    <td>{method_name}</td>
                    <td>{original_size // 1024} KB</td>
                    <td>-</td>
                    <td>-</td>
                    <td>-</td>
                    <td style="color: red;">❌ {message}</td>
                </tr>
                """)
        except Exception as e:
            results.append(f"""
            <tr>
                <td>{method_name}</td>
                <td>{original_size // 1024} KB</td>
                <td>-</td>
                <td>-</td>
                <td>-</td>
                <td style="color: red;">❌ Error: {str(e)}</td>
            </tr>
            """)

    # Cleanup
    os.remove(temp_input)

    return f"""
    <h2>📊 PDF Compression Analysis</h2>
    <p><strong>Original file:</strong> {file.filename} ({original_size // 1024} KB)</p>

    <table border="1" cellpadding="10" style="border-collapse: collapse;">
        <tr style="background: #f0f0f0;">
            <th>Method</th>
            <th>Original Size</th>
            <th>Compressed Size</th>
            <th>Final Ratio</th>
            <th>Reduction</th>
            <th>Result</th>
        </tr>
        {''.join(results)}
    </table>

    <h3>📝 Recommendations:</h3>
    <ul>
        <li>If all methods show similar sizes, your PDF is already well-compressed</li>
        <li>Text-heavy PDFs compress less than image-heavy PDFs</li>
        <li>Try converting to images if you need maximum compression</li>
        <li>Some PDFs have security restrictions that prevent compression</li>
    </ul>

    <p><a href="/debug-pdf">← Try another PDF</a> | <a href="/">← Main page</a></p>
    """


@app.route('/test-gs')
def test_ghostscript():
    """Test route to check Ghostscript installation"""
    gs_exe = find_ghostscript_executable()
    if gs_exe:
        try:
            result = subprocess.run([gs_exe, '--version'],
                                    capture_output=True,
                                    text=True,
                                    timeout=5)
            if result.returncode == 0:
                return f"""
                <h2>✅ Ghostscript Test Results</h2>
                <p><strong>Executable found:</strong> {gs_exe}</p>
                <p><strong>Version output:</strong></p>
                <pre>{result.stdout}</pre>
                <p><strong>Status:</strong> Ready to compress PDFs!</p>
                <p><a href="/">← Back to main page</a></p>
                """
            else:
                return f"""
                <h2>❌ Ghostscript Test Failed</h2>
                <p><strong>Executable:</strong> {gs_exe}</p>
                <p><strong>Error:</strong> {result.stderr}</p>
                <p><a href="/">← Back to main page</a></p>
                """
        except Exception as e:
            return f"""
            <h2>❌ Ghostscript Test Error</h2>
            <p><strong>Executable:</strong> {gs_exe}</p>
            <p><strong>Error:</strong> {str(e)}</p>
            <p><a href="/">← Back to main page</a></p>
            """
    else:
        # Try to find possible installations
        possible_locations = []
        if platform.system().lower() == 'windows':
            search_paths = [
                r'C:\Program Files\gs\gs*\bin\*.exe',
                r'C:\Program Files (x86)\gs\gs*\bin\*.exe'
            ]
            for path in search_paths:
                possible_locations.extend(glob.glob(path))

        return f"""
        <h2>❌ Ghostscript Not Found</h2>
        <p>Could not find Ghostscript executable in PATH or common locations.</p>

        <h3>Possible installations found:</h3>
        <ul>
        {''.join(f'<li>{loc}</li>' for loc in possible_locations) if possible_locations else '<li>None found</li>'}
        </ul>

        <h3>Troubleshooting:</h3>
        <ol>
            <li>Make sure Ghostscript is installed from: <a href="https://www.ghostscript.com/download/gsdnld.html" target="_blank">https://www.ghostscript.com/download/gsdnld.html</a></li>
            <li>Add Ghostscript to your system PATH</li>
            <li>Restart your command prompt/application</li>
        </ol>

        <h3>Test commands (try in Command Prompt):</h3>
        <ul>
            <li><code>gswin64c --version</code></li>
            <li><code>gswin32c --version</code></li>
            <li><code>gs --version</code></li>
        </ul>

        <p><a href="/">← Back to main page</a></p>
        """


@app.route('/cleanup')
def cleanup():
    """Clean up old files (optional endpoint for maintenance)"""
    try:
        # Clean upload folder
        for filename in os.listdir(UPLOAD_FOLDER):
            os.remove(os.path.join(UPLOAD_FOLDER, filename))

        # Clean compressed folder
        for filename in os.listdir(COMPRESSED_FOLDER):
            os.remove(os.path.join(COMPRESSED_FOLDER, filename))

        return "Cleanup completed"
    except Exception as e:
        return f"Cleanup error: {str(e)}"


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)