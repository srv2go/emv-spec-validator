"""
Ollama LLM Client

Provides interface to Ollama for local LLM inference.
Optimized for Windows with limited resources.
"""

import json
import time
from typing import Any, Dict, Generator, List, Optional, Union
import httpx
from loguru import logger
from pydantic import BaseModel


class OllamaMessage(BaseModel):
    """A message in the conversation."""
    role: str  # "system", "user", "assistant"
    content: str


class OllamaResponse(BaseModel):
    """Response from Ollama."""
    content: str
    model: str
    total_duration: Optional[int] = None
    load_duration: Optional[int] = None
    prompt_eval_count: Optional[int] = None
    eval_count: Optional[int] = None


class OllamaLLM:
    """
    Ollama LLM client optimized for Windows with limited resources.
    
    Features:
    - Automatic model fallback
    - Response streaming
    - Memory-efficient inference
    - Error handling and retries
    """
    
    def __init__(
        self,
        model: str = "mistral:7b-instruct-v0.3-q4_K_M",
        base_url: str = "http://localhost:11434",
        temperature: float = 0.2,
        max_tokens: int = 4096,
        fallback_model: str = "phi3:mini",
        timeout: int = 300,
        num_ctx: int = 8192,
        num_thread: int = 8
    ):
        """
        Initialize Ollama LLM client.
        
        Args:
            model: Primary model to use
            base_url: Ollama API base URL
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            fallback_model: Model to use if primary fails
            timeout: Request timeout in seconds
            num_ctx: Context window size
            num_thread: Number of CPU threads
        """
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.fallback_model = fallback_model
        self.timeout = timeout
        self.num_ctx = num_ctx
        self.num_thread = num_thread
        
        # HTTP client
        self._client = httpx.Client(timeout=timeout)
        
        # Track which model is currently active
        self._active_model = model
        
        # Thread safety for checking if LLM is busy
        import threading
        self._lock = threading.Lock()
        self._busy = False
        self._current_task = None
        
        logger.debug(f"Ollama LLM initialized with model: {model}")
    
    def is_busy(self) -> bool:
        """Check if the LLM is currently processing a request."""
        return self._busy
    
    def get_current_task(self) -> Optional[str]:
        """Get description of current task if busy."""
        return self._current_task if self._busy else None
    
    def health_check(self) -> bool:
        """
        Check if Ollama is running and model is available.
        
        Returns:
            True if healthy, raises exception otherwise
        """
        try:
            response = self._client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            
            models = response.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            
            # Check if our model is available
            model_base = self.model.split(":")[0]
            if not any(model_base in name for name in model_names):
                logger.warning(f"Model {self.model} not found, available: {model_names}")
                # Try fallback
                fallback_base = self.fallback_model.split(":")[0]
                if any(fallback_base in name for name in model_names):
                    self._active_model = self.fallback_model
                    logger.info(f"Using fallback model: {self.fallback_model}")
                else:
                    raise RuntimeError(f"Neither {self.model} nor {self.fallback_model} available")
            
            return True
            
        except httpx.ConnectError:
            raise RuntimeError(
                "Cannot connect to Ollama. Please ensure Ollama is running:\n"
                "  1. Open a terminal\n"
                "  2. Run: ollama serve\n"
                "  3. In another terminal: ollama pull mistral:7b-instruct-v0.3-q4_K_M"
            )
    
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None,
        json_mode: bool = False,
        task_description: str = "LLM generation"
    ) -> OllamaResponse:
        """
        Generate a response from the LLM.
        
        Args:
            prompt: The user prompt
            system_prompt: Optional system prompt
            temperature: Override default temperature
            max_tokens: Override default max tokens
            stop_sequences: Sequences that stop generation
            json_mode: Whether to expect JSON output
            task_description: Description of current task (for busy status)
            
        Returns:
            OllamaResponse with generated content
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        return self.chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stop_sequences=stop_sequences,
            json_mode=json_mode,
            task_description=task_description
        )
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None,
        json_mode: bool = False,
        task_description: str = "LLM generation"
    ) -> OllamaResponse:
        """
        Send a chat completion request.
        
        Args:
            messages: List of messages with role and content
            temperature: Override default temperature
            max_tokens: Override default max tokens
            stop_sequences: Sequences that stop generation
            json_mode: Whether to expect JSON output
            task_description: Description of current task (for busy status)
            
        Returns:
            OllamaResponse with generated content
        """
        payload = {
            "model": self._active_model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature or self.temperature,
                "num_predict": max_tokens or self.max_tokens,
                "num_ctx": self.num_ctx,
                "num_thread": self.num_thread,
            }
        }
        
        if stop_sequences:
            payload["options"]["stop"] = stop_sequences
        
        if json_mode:
            payload["format"] = "json"
        
        start_time = time.time()
        
        # Set busy flag
        self._busy = True
        self._current_task = task_description
        
        try:
            response = self._client.post(
                f"{self.base_url}/api/chat",
                json=payload
            )
            response.raise_for_status()
            
            data = response.json()
            
            return OllamaResponse(
                content=data.get("message", {}).get("content", ""),
                model=data.get("model", self._active_model),
                total_duration=data.get("total_duration"),
                load_duration=data.get("load_duration"),
                prompt_eval_count=data.get("prompt_eval_count"),
                eval_count=data.get("eval_count")
            )
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Ollama API error: {e}")
            
            # Try fallback model
            if self._active_model != self.fallback_model:
                logger.info(f"Trying fallback model: {self.fallback_model}")
                self._active_model = self.fallback_model
                return self.chat(messages, temperature, max_tokens, stop_sequences, json_mode, task_description)
            
            raise
        
        except Exception as e:
            logger.error(f"Generation error: {e}")
            raise
        
        finally:
            # Clear busy flag
            self._busy = False
            self._current_task = None
    
    def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Generator[str, None, None]:
        """
        Stream a response from the LLM.
        
        Args:
            prompt: The user prompt
            system_prompt: Optional system prompt
            temperature: Override default temperature
            max_tokens: Override default max tokens
            
        Yields:
            Chunks of generated text
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": self._active_model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": temperature or self.temperature,
                "num_predict": max_tokens or self.max_tokens,
                "num_ctx": self.num_ctx,
                "num_thread": self.num_thread,
            }
        }
        
        try:
            with self._client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=payload
            ) as response:
                response.raise_for_status()
                
                for line in response.iter_lines():
                    if line:
                        data = json.loads(line)
                        content = data.get("message", {}).get("content", "")
                        if content:
                            yield content
                        
                        if data.get("done", False):
                            break
                            
        except Exception as e:
            logger.error(f"Stream error: {e}")
            raise
    
    def get_available_models(self) -> List[Dict[str, Any]]:
        """
        Get list of available models in Ollama.
        
        Returns:
            List of model information dictionaries
        """
        try:
            response = self._client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            return response.json().get("models", [])
        except Exception as e:
            logger.error(f"Failed to get models: {e}")
            return []
    
    def pull_model(self, model_name: str) -> bool:
        """
        Pull a model from Ollama registry.
        
        Args:
            model_name: Name of the model to pull
            
        Returns:
            True if successful
        """
        logger.info(f"Pulling model: {model_name}")
        
        try:
            with self._client.stream(
                "POST",
                f"{self.base_url}/api/pull",
                json={"name": model_name},
                timeout=3600  # 1 hour timeout for large models
            ) as response:
                response.raise_for_status()
                
                for line in response.iter_lines():
                    if line:
                        data = json.loads(line)
                        status = data.get("status", "")
                        logger.debug(f"Pull status: {status}")
                        
                        if "error" in data:
                            raise RuntimeError(data["error"])
            
            logger.info(f"Model {model_name} pulled successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to pull model: {e}")
            raise
    
    def __del__(self):
        """Cleanup HTTP client."""
        if hasattr(self, "_client"):
            self._client.close()


# =============================================================================
# SPECIALIZED LLM PROMPTS FOR EMV VALIDATION
# =============================================================================

class EMVPrompts:
    """Pre-defined prompts optimized for EMV specification validation."""
    
    SYSTEM_PROMPT = """You are an expert EMV payment technology specialist with deep knowledge of:
- EMV Books 1-4 and Contactless Books A-D
- Payment network specifications (Visa, Mastercard, Amex, Discover)
- PCI DSS, PTS, and other security standards
- Contact, contactless, HCE, and Secure Element implementations
- Transaction flows, cryptographic operations, and security protocols

Your role is to analyze payment specifications for compliance, technical accuracy, 
and implementation feasibility. Be precise, cite specific requirements, and provide 
actionable recommendations.

Always structure your responses with:
1. Clear findings with severity (Critical/Major/Minor/Informational)
2. Specific references to relevant standards
3. Concrete recommendations for remediation
4. Confidence level for each finding"""
    
    COMPLIANCE_CHECK_TEMPLATE = """Analyze the following specification excerpt for compliance with {framework}:

SPECIFICATION:
{spec_content}

REFERENCE REQUIREMENTS:
{reference_content}

Identify any compliance gaps, missing requirements, or deviations from the standard.
For each finding, provide:
- Title
- Severity (Critical/Major/Minor/Informational)
- Specific requirement violated
- Evidence from the specification
- Recommendation

Respond in JSON format:
{{
    "findings": [
        {{
            "title": "string",
            "severity": "string",
            "requirement_id": "string",
            "evidence": "string",
            "recommendation": "string",
            "confidence": 0.0-1.0
        }}
    ],
    "overall_compliance_score": 0.0-1.0
}}"""
    
    FLOW_VALIDATION_TEMPLATE = """Analyze the following transaction flow specification:

FLOW DESCRIPTION:
{flow_content}

Validate:
1. Sequence correctness per EMV standards
2. State transitions and conditions
3. Error handling completeness
4. Timing requirements
5. Cryptographic operations sequence

Respond in JSON format:
{{
    "valid": true/false,
    "issues": [
        {{
            "step": "string",
            "issue": "string",
            "severity": "string",
            "expected": "string",
            "recommendation": "string"
        }}
    ],
    "missing_states": [],
    "timing_concerns": []
}}"""
    
    TECHNICAL_REVIEW_TEMPLATE = """Review the following technical specification for clarity and consistency:

CONTENT:
{content}

Evaluate:
1. Terminology consistency with EMV glossary
2. Clarity and unambiguity of requirements
3. Completeness of technical descriptions
4. Cross-reference accuracy
5. Implementation guidance quality

Respond in JSON format:
{{
    "clarity_score": 0.0-1.0,
    "consistency_score": 0.0-1.0,
    "issues": [
        {{
            "type": "terminology|clarity|completeness|cross_reference",
            "location": "string",
            "issue": "string",
            "suggestion": "string"
        }}
    ]
}}"""
    
    DESIGN_REVIEW_TEMPLATE = """Assess the technical design in this specification:

DESIGN:
{design_content}

Evaluate:
1. Technical feasibility
2. Security considerations
3. Performance implications
4. Interoperability with existing systems
5. Backward compatibility concerns

Respond in JSON format:
{{
    "feasibility_score": 0.0-1.0,
    "security_score": 0.0-1.0,
    "concerns": [
        {{
            "category": "feasibility|security|performance|interoperability|compatibility",
            "concern": "string",
            "severity": "string",
            "mitigation": "string"
        }}
    ],
    "recommendations": []
}}"""
