"""
Fine-tuning Script using LoRA (Parameter Efficient Fine-Tuning)
Uses Hugging Face transformers with PEFT (Parameter-Efficient Fine-Tuning)
"""
import os
import json
from datetime import datetime
from typing import Optional

try:
    import torch
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        TrainingArguments,
        Trainer,
        DataCollatorForLanguageModeling
    )
    from peft import LoraConfig, get_peft_model, TaskType
    from datasets import load_dataset
    DEPS_AVAILABLE = True
except ImportError:
    DEPS_AVAILABLE = False
    print("⚠️  Fine-tuning dependencies not installed. Run: pip install torch transformers peft datasets accelerate")

class ExpenseModelTrainer:
    def __init__(self, model_name: str = "microsoft/phi-2"):
        """
        Initialize trainer with a small efficient model
        Options: microsoft/phi-2 (2.7B), TinyLlama/TinyLlama-1.1B-Chat-v1.0
        """
        self.model_name = model_name
        self.output_dir = "fine_tuned_model"
        
    def prepare_dataset(self, data_file: str = "hf_training_data.jsonl"):
        """Load and prepare dataset"""
        if not os.path.exists(data_file):
            raise FileNotFoundError(f"Training data not found: {data_file}")
        
        # Load dataset
        dataset = load_dataset('json', data_files=data_file, split='train')
        
        # Split into train/validation
        dataset = dataset.train_test_split(test_size=0.1, seed=42)
        
        return dataset
    
    def tokenize_function(self, examples, tokenizer):
        """Tokenize the text data"""
        return tokenizer(
            examples["text"],
            truncation=True,
            max_length=512,
            padding="max_length"
        )
    
    def train(self, epochs: int = 3, batch_size: int = 4):
        """
        Fine-tune model using LoRA
        """
        if not DEPS_AVAILABLE:
            print("❌ Cannot train: Missing dependencies")
            return None
        
        print(f"🚀 Starting fine-tuning with {self.model_name}...")
        
        # Load tokenizer and model
        tokenizer = AutoTokenizer.from_pretrained(self.model_name, trust_remote_code=True)
        tokenizer.pad_token = tokenizer.eos_token
        
        model = AutoModelForCausalLM.from_pretrained(
            self.model_name,
            trust_remote_code=True,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            device_map="auto"
        )
        
        # Configure LoRA
        lora_config = LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=8,  # LoRA rank
            lora_alpha=32,
            lora_dropout=0.1,
            target_modules=["q_proj", "v_proj"]  # Attention layers
        )
        
        # Apply LoRA to model
        model = get_peft_model(model, lora_config)
        model.print_trainable_parameters()
        
        # Load dataset
        dataset = self.prepare_dataset()
        
        # Tokenize dataset
        tokenized_dataset = dataset.map(
            lambda x: self.tokenize_function(x, tokenizer),
            batched=True,
            remove_columns=dataset["train"].column_names
        )
        
        # Training arguments
        training_args = TrainingArguments(
            output_dir=self.output_dir,
            num_train_epochs=epochs,
            per_device_train_batch_size=batch_size,
            per_device_eval_batch_size=batch_size,
            learning_rate=2e-4,
            warmup_steps=100,
            logging_steps=10,
            evaluation_strategy="steps",
            eval_steps=50,
            save_strategy="epoch",
            save_total_limit=2,
            fp16=torch.cuda.is_available(),
            report_to="none"
        )
        
        # Data collator
        data_collator = DataCollatorForLanguageModeling(
            tokenizer=tokenizer,
            mlm=False
        )
        
        # Create trainer
        trainer = Trainer(
            model=model,
            args=training_args,
            train_dataset=tokenized_dataset["train"],
            eval_dataset=tokenized_dataset["test"],
            data_collator=data_collator
        )
        
        # Train
        print("🔥 Training started...")
        trainer.train()
        
        # Save model
        trainer.save_model(self.output_dir)
        tokenizer.save_pretrained(self.output_dir)
        
        # Save training metadata
        metadata = {
            "model_name": self.model_name,
            "training_date": datetime.now().isoformat(),
            "epochs": epochs,
            "batch_size": batch_size,
            "lora_config": {
                "r": lora_config.r,
                "alpha": lora_config.lora_alpha,
                "dropout": lora_config.lora_dropout
            }
        }
        
        with open(f"{self.output_dir}/metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)
        
        print(f"✅ Fine-tuning complete! Model saved to {self.output_dir}")
        return self.output_dir

def quick_train():
    """Quick training script for demonstration"""
    # Check if dependencies are available
    if not DEPS_AVAILABLE:
        print("\n📦 Install fine-tuning dependencies first:")
        print("pip install torch transformers peft datasets accelerate bitsandbytes")
        return
    
    # Generate training data if not exists
    from app.finetuning.data_generator import TrainingDataGenerator
    
    generator = TrainingDataGenerator()
    if not os.path.exists("hf_training_data.jsonl"):
        count = generator.export_for_huggingface()
        print(f"✓ Generated {count} training examples")
    
    # Train model
    trainer = ExpenseModelTrainer(model_name="TinyLlama/TinyLlama-1.1B-Chat-v1.0")
    trainer.train(epochs=2, batch_size=2)

if __name__ == "__main__":
    quick_train()
