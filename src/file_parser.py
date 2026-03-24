"""
文件解析模块 - 整合文件名解码和 OCR
"""
import io
import os
import zipfile
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
from datetime import datetime

from filename_decoder import decode_filename
from ocr_manager import OCRManager, ocr_recognize

# 可选依赖
try:
    import fitz  # PyMuPDF
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False

try:
    import docx
    DOCX_SUPPORT = True
except ImportError:
    DOCX_SUPPORT = False

try:
    import rarfile
    RAR_SUPPORT = True
except ImportError:
    RAR_SUPPORT = False

try:
    import py7zr
    SEVENZ_SUPPORT = True
except ImportError:
    SEVENZ_SUPPORT = False


@dataclass
class ParseResult:
    """解析结果数据结构"""
    original_name: str
    decoded_name: str
    content: str
    error: str = None
    file_size: int = 0
    parse_time: float = 0.0
    ocr_engine: str = None


def decode_filename_safe(filename: str) -> str:
    """安全解码文件名"""
    try:
        return decode_filename(filename)
    except Exception as e:
        return filename


def extract_archive_files(file_bytes: bytes, file_name: str) -> List[Dict]:
    """批量解压压缩文件"""
    extracted_files = []
    supported_ext = ('.pdf', '.docx', '.doc')
    
    try:
        if file_name.lower().endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                for item in zf.namelist():
                    if item.lower().endswith(supported_ext):
                        raw_bytes = zf.read(item)
                        # 尝试解码文件名
                        decoded_name = decode_filename_safe(os.path.basename(item))
                        extracted_files.append({
                            'name': decoded_name,
                            'original_name': item,
                            'bytes': raw_bytes
                        })
        
        elif file_name.lower().endswith('.rar') and RAR_SUPPORT:
            import tempfile
            with tempfile.NamedTemporaryFile(delete=False, suffix='.rar') as tmp:
                tmp.write(file_bytes)
                tmp_path = tmp.name
            try:
                with rarfile.RarFile(tmp_path) as rf:
                    for item in rf.namelist():
                        if item.lower().endswith(supported_ext):
                            raw_bytes = rf.read(item)
                            decoded_name = decode_filename_safe(os.path.basename(item))
                            extracted_files.append({
                                'name': decoded_name,
                                'original_name': item,
                                'bytes': raw_bytes
                            })
            finally:
                os.unlink(tmp_path)
        
        elif file_name.lower().endswith(('.7z', '.7zip')) and SEVENZ_SUPPORT:
            import tempfile
            with tempfile.NamedTemporaryFile(delete=False, suffix='.7z') as tmp:
                tmp.write(file_bytes)
                tmp_path = tmp.name
            try:
                with py7zr.SevenZipFile(tmp_path, mode='r') as zf:
                    for name, bio in zf.readall().items():
                        if name.lower().endswith(supported_ext):
                            raw_bytes = bio.read()
                            decoded_name = decode_filename_safe(os.path.basename(name))
                            extracted_files.append({
                                'name': decoded_name,
                                'original_name': name,
                                'bytes': raw_bytes
                            })
            finally:
                os.unlink(tmp_path)
    except Exception as e:
        print(f"解压失败 {file_name}: {str(e)}")
    
    return extracted_files


async def parse_single_file(
    item: Dict,
    ocr_manager: OCRManager = None,
    use_ocr: bool = False
) -> ParseResult:
    """
    单文件解析
    
    Args:
        item: {'name': str, 'bytes': bytes, 'original_name': str}
        ocr_manager: OCR 管理器实例
        use_ocr: 是否启用 OCR
    
    Returns:
        ParseResult
    """
    start_time = datetime.now().timestamp()
    
    file_name = item.get('name', 'unknown')
    original_name = item.get('original_name', file_name)
    content_bytes = item.get('bytes', b'')
    file_size = len(content_bytes)
    
    text = ""
    error_msg = None
    ocr_engine = None
    
    try:
        # 根据文件类型解析
        if file_name.lower().endswith('.pdf'):
            text = await extract_text_from_pdf(content_bytes, use_ocr, ocr_manager)
        elif file_name.lower().endswith('.docx'):
            text = extract_text_from_docx(content_bytes)
        elif file_name.lower().endswith('.doc'):
            text = await extract_text_from_doc(content_bytes, use_ocr, ocr_manager)
        else:
            error_msg = "不支持的文件类型"
        
        # 检查解析结果
        if len(text) < 50 and not error_msg:
            if use_ocr and ocr_manager:
                # 尝试 OCR
                result = await ocr_manager.recognize(content_bytes, file_ext=file_name.split('.')[-1])
                if result['success']:
                    text = result['text']
                    ocr_engine = result['engine']
            
            if len(text) < 50:
                error_msg = "提取文本过短，可能解析失败"
    
    except Exception as e:
        error_msg = f"解析异常: {str(e)}"
    
    parse_time = datetime.now().timestamp() - start_time
    
    return ParseResult(
        original_name=original_name,
        decoded_name=file_name,
        content=text,
        error=error_msg,
        file_size=file_size,
        parse_time=parse_time,
        ocr_engine=ocr_engine
    )


async def extract_text_from_pdf(
    file_bytes: bytes,
    use_ocr: bool = False,
    ocr_manager: OCRManager = None
) -> str:
    """解析 PDF 文本"""
    if not PDF_SUPPORT:
        return "PDF 解析需要 pymupdf: pip install pymupdf"
    
    text = ""
    
    # 1. 先用 PyMuPDF 提取文本
    try:
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            for page in doc:
                text += page.get_text() + "\n"
    except Exception as e:
        return f"PDF 解析错误: {str(e)}"
    
    # 2. 如果文本太短，使用 OCR
    if len(text) < 50 and use_ocr and ocr_manager:
        result = await ocr_manager.recognize(file_bytes, file_ext='pdf')
        if result['success']:
            text = result['text']
    
    return text


def extract_text_from_docx(file_bytes: bytes) -> str:
    """解析 DOCX 文本"""
    if not DOCX_SUPPORT:
        return "DOCX 解析需要 python-docx: pip install python-docx"
    
    text = ""
    try:
        doc = docx.Document(io.BytesIO(file_bytes))
        
        # 提取段落
        for para in doc.paragraphs:
            if para.text.strip():
                text += para.text + "\n"
        
        # 提取表格
        for table in doc.tables:
            for row in table.rows:
                row_text = []
                for cell in row.cells:
                    if cell.text.strip():
                        row_text.append(cell.text.strip())
                if row_text:
                    text += " | ".join(row_text) + "\n"
    except Exception as e:
        return f"DOCX 解析错误: {str(e)}"
    
    return text


async def extract_text_from_doc(
    file_bytes: bytes,
    use_ocr: bool = False,
    ocr_manager: OCRManager = None
) -> str:
    """
    解析旧版 DOC 文件
    
    旧版 DOC 是二进制格式，使用 PyMuPDF 或 OCR 解析
    """
    text = ""
    
    # 1. 尝试用 PyMuPDF 解析
    if PDF_SUPPORT:
        try:
            with fitz.open(stream=file_bytes, filetype="doc") as doc:
                for page in doc:
                    text += page.get_text() + "\n"
        except Exception as e:
            text = ""
    
    # 2. 如果失败或文本太短，使用 OCR
    if len(text) < 50 and use_ocr and ocr_manager:
        # 先将 DOC 转为图片再 OCR
        if PDF_SUPPORT:
            try:
                with fitz.open(stream=file_bytes, filetype="doc") as doc:
                    all_text = []
                    for page_num in range(len(doc)):
                        page = doc[page_num]
                        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                        img_bytes = pix.tobytes("png")
                        
                        result = await ocr_manager.recognize(img_bytes, file_ext='png')
                        if result['success']:
                            all_text.append(result['text'])
                    
                    if all_text:
                        text = "\n".join(all_text)
            except Exception as e:
                if not text:
                    text = f"DOC OCR 解析错误: {str(e)}"
    
    if not text:
        text = "旧版 DOC 解析失败，建议转换为 DOCX 或 PDF 后重试"
    
    return text
