"""
Inference with Fine-tuned Model
Compare fine-tuned vs base model predictions
"""
import os
import json
from typing import Dict, Optional

try:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel
    DEPS_AVAILABLE = True
except ImportError:
    DEPS_AVAILABLE = False

class FineTunedPredictor:
    def __init__(self, model_path: str = "fine_tuned_model"):
        """Load fine-tuned model"""
        self.model_path = model_path
        self.model = None
        self.tokenizer = None
        self.metadata = {}
        
        if os.path.exists(model_path) and DEPS_AVAILABLE:
            self._load_model()
        
    def _load_model(self):
        """Load the fine-tuned model and tokenizer"""
        try:
            # Load metadata
            metadata_path = f"{self.model_path}/metadata.json"
            if os.path.exists(metadata_path):
                with open(metadata_path, 'r') as f:
                    self.metadata = json.load(f)
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.model_path,
                trust_remote_code=True
            )
            
            # Load base model
            base_model_name = self.metadata.get('model_name', 'TinyLlama/TinyLlama-1.1B-Chat-v1.0')
            base_model = AutoModelForCausalLM.from_pretrained(
                base_model_name,
                trust_remote_code=True,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                device_map="auto"
            )
            
            # Load LoRA weights
            self.model = PeftModel.from_pretrained(base_model, self.model_path)
            self.model.eval()
            
            print(f"✅ Fine-tuned model loaded from {self.model_path}")
        except Exception as e:
            print(f"⚠️  Could not load fine-tuned model: {e}")
            self.model = None
    
    def predict(self, instruction: str, input_text: str) -> str:
        """Make prediction using fine-tuned model"""
        if not self.model or not self.tokenizer:
            return "Fine-tuned model not available"
        
        # Format prompt
        prompt = f"### Instruction:\n{instruction}\n\n### Input:\n{input_text}\n\n### Response:\n"
        
        # Tokenize
        inputs = self.tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
        
        if torch.cuda.is_available():
            inputs = {k: v.cuda() for k, v in inputs.items()}
        
        # Generate
        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=100,
                temperature=0.7,
                do_sample=True,
                top_p=0.9
            )
        
        # Decode
        response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
        
        # Extract only the response part
        if "### Response:" in response:
            response = response.split("### Response:")[-1].strip()
        
        return response
    
    def classify_category(self, merchant: str, amount: float, description: str = "") -> str:
        """Classify expense category"""
        instruction = "Classify the expense category based on the merchant and description."
        input_text = f"Merchant: {merchant}\nAmount: ₹{amount}\nDescription: {description}"
        
        response = self.predict(instruction, input_text)
        
        # Extract category from response
        for category in ["Food", "Travel", "Hotel", "Other"]:
            if category.lower() in response.lower():
                return category
        
        return "Other"
    
    def validate_claim(self, category: str, amount: float, merchant: str, employee: str) -> Dict:
        """Validate expense claim"""
        instruction = "Determine if this expense claim should be approved or rejected based on company policy."
        input_text = f"Category: {category}\nAmount: ₹{amount}\nMerchant: {merchant}\nEmployee: {employee}"
        
        response = self.predict(instruction, input_text)
        
        # Parse response
        status = "Approved" if "approved" in response.lower() else "Rejected"
        
        return {
            "status": status,
            "reason": response
        }
    
    def is_available(self) -> bool:
        """Check if fine-tuned model is available"""
        return self.model is not None and self.tokenizer is not None

# Singleton instance
_predictor = None

def get_finetuned_predictor() -> Optional[FineTunedPredictor]:
    """Get fine-tuned predictor singleton"""
    global _predictor
    if _predictor is None:
        _predictor = FineTunedPredictor()
    return _predictor if _predictor.is_available() else None

if __name__ == "__main__":
    # Test predictions
    predictor = FineTunedPredictor()
    
    if predictor.is_available():
        # Test category classification
        category = predictor.classify_category("Zomato", 450, "Team lunch")
        print(f"Predicted Category: {category}")
        
        # Test validation
        result = predictor.validate_claim("Food", 8500, "Restaurant", "John Doe")
        print(f"Validation: {result}")
    else:
        print("Fine-tuned model not available. Train first using train_model.py")
