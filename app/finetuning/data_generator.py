"""
Training Data Generator for Fine-tuning
Converts expense claims into training format
"""
import json
import os
from typing import List, Dict

class TrainingDataGenerator:
    def __init__(self, claims_file: str = "claims_data.json"):
        self.claims_file = claims_file
        
    def load_claims(self) -> List[Dict]:
        """Load existing claims data"""
        if os.path.exists(self.claims_file):
            with open(self.claims_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return []
    
    def generate_training_data(self) -> List[Dict]:
        """
        Generate training data in instruction-response format
        Format: {"instruction": "...", "input": "...", "output": "..."}
        """
        claims = self.load_claims()
        training_data = []
        
        # Task 1: Category Classification
        for claim in claims:
            if claim.get('category') and claim.get('merchant'):
                training_data.append({
                    "instruction": "Classify the expense category based on the merchant and description.",
                    "input": f"Merchant: {claim['merchant']}\nAmount: ₹{claim['amount']}\nDescription: {claim.get('reason', 'N/A')}",
                    "output": claim['category']
                })
        
        # Task 2: Approval Decision
        for claim in claims:
            status = claim.get('status', 'Pending')
            reason = claim.get('validation_reason', '')
            training_data.append({
                "instruction": "Determine if this expense claim should be approved or rejected based on company policy.",
                "input": f"Category: {claim.get('category', 'Other')}\nAmount: ₹{claim['amount']}\nMerchant: {claim.get('merchant', 'Unknown')}\nEmployee: {claim['name']}",
                "output": f"Status: {status}\nReason: {reason}"
            })
        
        # Task 3: Policy Violation Detection
        for claim in claims:
            if claim.get('status') == 'Rejected':
                training_data.append({
                    "instruction": "Identify policy violations in this expense claim.",
                    "input": f"Category: {claim.get('category')}\nAmount: ₹{claim['amount']}\nDate: {claim.get('date')}",
                    "output": claim.get('validation_reason', 'Policy violation detected')
                })
        
        return training_data
    
    def save_training_data(self, output_file: str = "training_data.json"):
        """Save training data to JSON file"""
        data = self.generate_training_data()
        
        # Create synthetic data if claims are insufficient
        if len(data) < 50:
            data.extend(self._generate_synthetic_examples())
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        return len(data)
    
    def _generate_synthetic_examples(self) -> List[Dict]:
        """Generate synthetic training examples"""
        synthetic = []
        
        # Food category examples
        food_merchants = ["Zomato", "Swiggy", "McDonald's", "Starbucks", "Domino's"]
        for merchant in food_merchants:
            synthetic.append({
                "instruction": "Classify the expense category based on the merchant and description.",
                "input": f"Merchant: {merchant}\nAmount: ₹450\nDescription: Team lunch",
                "output": "Food"
            })
        
        # Travel category examples
        travel_merchants = ["Uber", "Ola", "IRCTC", "IndiGo", "SpiceJet"]
        for merchant in travel_merchants:
            synthetic.append({
                "instruction": "Classify the expense category based on the merchant and description.",
                "input": f"Merchant: {merchant}\nAmount: ₹850\nDescription: Client meeting travel",
                "output": "Travel"
            })
        
        # Hotel category examples
        hotel_merchants = ["Taj Hotels", "OYO", "Booking.com", "MakeMyTrip", "Airbnb"]
        for merchant in hotel_merchants:
            synthetic.append({
                "instruction": "Classify the expense category based on the merchant and description.",
                "input": f"Merchant: {merchant}\nAmount: ₹5000\nDescription: Business trip accommodation",
                "output": "Hotel"
            })
        
        # Policy violation examples
        synthetic.append({
            "instruction": "Determine if this expense claim should be approved or rejected based on company policy.",
            "input": "Category: Food\nAmount: ₹8500\nMerchant: Restaurant\nEmployee: John Doe",
            "output": "Status: Rejected\nReason: Food expense of ₹8,500 exceeds monthly limit of ₹6,000"
        })
        
        synthetic.append({
            "instruction": "Determine if this expense claim should be approved or rejected based on company policy.",
            "input": "Category: Travel\nAmount: ₹2500\nMerchant: Uber\nEmployee: Jane Smith",
            "output": "Status: Approved\nReason: Within travel budget limit of ₹150,000"
        })
        
        return synthetic
    
    def export_for_huggingface(self, output_file: str = "hf_training_data.jsonl"):
        """Export in Hugging Face format (JSONL)"""
        data = self.generate_training_data()
        
        if len(data) < 50:
            data.extend(self._generate_synthetic_examples())
        
        # Convert to conversational format for instruction tuning
        formatted_data = []
        for item in data:
            text = f"### Instruction:\n{item['instruction']}\n\n### Input:\n{item['input']}\n\n### Response:\n{item['output']}"
            formatted_data.append({"text": text})
        
        with open(output_file, 'w', encoding='utf-8') as f:
            for item in formatted_data:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')
        
        return len(formatted_data)

if __name__ == "__main__":
    generator = TrainingDataGenerator()
    count = generator.save_training_data()
    print(f"✓ Generated {count} training examples → training_data.json")
    
    hf_count = generator.export_for_huggingface()
    print(f"✓ Generated {hf_count} HF examples → hf_training_data.jsonl")
