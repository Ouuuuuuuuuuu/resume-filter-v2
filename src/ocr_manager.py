"""
OCR 管理器 - 多路 OCR 自动降级
优先级：DeepSeek OCR → PaddleOCR → Tesseract
"""
import io
import base64
import asyncio
from typing import Optional, Dict, Any


class OCRManager:
    """OCR 管理器，支持多路降级"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key
        self.engines = {
            'deepseek': None,
            'paddle': None,
            'tesseract': None
        }
        self._init_engines()
    
    def _init_engines(self):
        """初始化 OCR 引擎"""
        # 检查 DeepSeek OCR（通过 API）
        if self.api_key:
            self.engines['deepseek'] = True
        
        # 检查 PaddleOCR
        try:
            from paddleocr import PaddleOCR
            self.engines['paddle'] = PaddleOCR(
                use_angle_cls=True,
                lang='ch',
                show_log=False
            )
        except Exception as e:
            print(f"PaddleOCR 初始化失败: {e}")
            self.engines['paddle'] = None
        
        # 检查 Tesseract
        try:
            import pytesseract
            from PIL import Image
            pytesseract.get_tesseract_version()
            self.engines['tesseract'] = pytesseract
        except Exception as e:
            print(f"Tesseract 初始化失败: {e}")
            self.engines['tesseract'] = None
    
    def get_available_engines(self) -> list:
        """获取可用的 OCR 引擎列表"""
        available = []
        for name, engine in self.engines.items():
            if engine is not None:
                available.append(name)
        return available
    
    async def recognize(self, file_bytes: bytes, file_ext: str = 'pdf') -> Dict[str, Any]:
        """
        OCR 识别，自动降级
        
        Returns:
            {
                'text': str,
                'engine': str,
                'success': bool,
                'error': str
            }
        """
        # 1. 首选 DeepSeek OCR
        if self.engines.get('deepseek'):
            try:
                result = await self._deepseek_ocr(file_bytes, file_ext)
                if result['success'] and len(result['text']) > 50:
                    return result
            except Exception as e:
                print(f"DeepSeek OCR 失败: {e}")
        
        # 2. 备选 PaddleOCR
        if self.engines.get('paddle'):
            try:
                result = self._paddle_ocr(file_bytes, file_ext)
                if result['success'] and len(result['text']) > 50:
                    return result
            except Exception as e:
                print(f"PaddleOCR 失败: {e}")
        
        # 3. 兜底 Tesseract
        if self.engines.get('tesseract'):
            try:
                result = self._tesseract_ocr(file_bytes, file_ext)
                if result['success'] and len(result['text']) > 50:
                    return result
            except Exception as e:
                print(f"Tesseract OCR 失败: {e}")
        
        # 全部失败
        return {
            'text': '',
            'engine': 'none',
            'success': False,
            'error': '所有 OCR 引擎均不可用'
        }
    
    async def _deepseek_ocr(self, file_bytes: bytes, file_ext: str) -> Dict[str, Any]:
        """DeepSeek 多模态 OCR"""
        import aiohttp
        import json
        
        # 将文件转为 base64
        base64_data = base64.b64encode(file_bytes).decode('utf-8')
        
        # 构建 data URL
        mime_type = {
            'pdf': 'application/pdf',
            'png': 'image/png',
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'bmp': 'image/bmp'
        }.get(file_ext.lower(), 'application/octet-stream')
        
        data_url = f"data:{mime_type};base64,{base64_data}"
        
        url = "https://api.siliconflow.cn/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": "deepseek-ai/DeepSeek-V3",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": data_url}
                        },
                        {
                            "type": "text",
                            "text": "请识别图片/PDF中的全部文字内容，保持原有排版格式返回。如果是简历，请完整提取所有信息。"
                        }
                    ]
                }
            ],
            "max_tokens": 4000,
            "temperature": 0.1
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload, timeout=60) as response:
                if response.status != 200:
                    error_text = await response.text()
                    return {
                        'text': '',
                        'engine': 'deepseek',
                        'success': False,
                        'error': f"API 错误: {response.status}"
                    }
                
                data = await response.json()
                text = data['choices'][0]['message']['content']
                
                return {
                    'text': text,
                    'engine': 'deepseek',
                    'success': True,
                    'error': None
                }
    
    def _paddle_ocr(self, file_bytes: bytes, file_ext: str) -> Dict[str, Any]:
        """PaddleOCR 识别"""
        from PIL import Image
        import fitz  # PyMuPDF
        
        ocr = self.engines['paddle']
        all_text = []
        
        try:
            if file_ext.lower() == 'pdf':
                # PDF 转为图片
                with fitz.open(stream=file_bytes, filetype="pdf") as doc:
                    for page_num in range(len(doc)):
                        page = doc[page_num]
                        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                        img_bytes = pix.tobytes("png")
                        img = Image.open(io.BytesIO(img_bytes))
                        
                        # OCR 识别
                        result = ocr.ocr(img, cls=True)
                        if result and result[0]:
                            texts = [line[1][0] for line in result[0]]
                            all_text.extend(texts)
            else:
                # 直接识别图片
                img = Image.open(io.BytesIO(file_bytes))
                result = ocr.ocr(img, cls=True)
                if result and result[0]:
                    texts = [line[1][0] for line in result[0]]
                    all_text.extend(texts)
            
            return {
                'text': '\n'.join(all_text),
                'engine': 'paddle',
                'success': len(all_text) > 0,
                'error': None
            }
        except Exception as e:
            return {
                'text': '',
                'engine': 'paddle',
                'success': False,
                'error': str(e)
            }
    
    def _tesseract_ocr(self, file_bytes: bytes, file_ext: str) -> Dict[str, Any]:
        """Tesseract OCR 识别"""
        from PIL import Image
        import fitz  # PyMuPDF
        
        pytesseract = self.engines['tesseract']
        all_text = []
        
        try:
            if file_ext.lower() == 'pdf':
                # PDF 转为图片
                with fitz.open(stream=file_bytes, filetype="pdf") as doc:
                    for page_num in range(len(doc)):
                        page = doc[page_num]
                        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                        img_bytes = pix.tobytes("png")
                        img = Image.open(io.BytesIO(img_bytes))
                        
                        # OCR 识别（中文+英文）
                        text = pytesseract.image_to_string(img, lang='chi_sim+eng')
                        all_text.append(text)
            else:
                # 直接识别图片
                img = Image.open(io.BytesIO(file_bytes))
                text = pytesseract.image_to_string(img, lang='chi_sim+eng')
                all_text.append(text)
            
            return {
                'text': '\n'.join(all_text),
                'engine': 'tesseract',
                'success': len(all_text) > 0 and len(''.join(all_text).strip()) > 20,
                'error': None
            }
        except Exception as e:
            return {
                'text': '',
                'engine': 'tesseract',
                'success': False,
                'error': str(e)
            }


# 便捷函数
async def ocr_recognize(file_bytes: bytes, file_ext: str = 'pdf', api_key: str = None) -> str:
    """
    便捷 OCR 识别函数
    
    Returns:
        识别到的文本（失败返回空字符串）
    """
    manager = OCRManager(api_key=api_key)
    result = await manager.recognize(file_bytes, file_ext)
    return result['text'] if result['success'] else ''
