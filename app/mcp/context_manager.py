"""
Model Context Protocol (MCP) Implementation
Manages conversation context across multiple LLM interactions
"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import json

class ConversationContext:
    """Manages conversation history and context for MCP"""
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.messages: List[Dict[str, Any]] = []
        self.metadata: Dict[str, Any] = {
            "created_at": datetime.now().isoformat(),
            "last_updated": datetime.now().isoformat(),
            "turn_count": 0
        }
        self.context_data: Dict[str, Any] = {}
    
    def add_message(self, role: str, content: str, function_call: Optional[Dict] = None):
        """Add a message to the conversation history"""
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        }
        
        if function_call:
            message["function_call"] = function_call
        
        self.messages.append(message)
        self.metadata["last_updated"] = datetime.now().isoformat()
        self.metadata["turn_count"] += 1
    
    def add_function_result(self, function_name: str, result: str):
        """Add function call result to context"""
        self.messages.append({
            "role": "function",
            "name": function_name,
            "content": result,
            "timestamp": datetime.now().isoformat()
        })
    
    def get_messages_for_llm(self, max_history: int = 10) -> List[Dict[str, str]]:
        """Get formatted messages for LLM API call"""
        # Return recent messages only to avoid token limits
        recent_messages = self.messages[-max_history:] if len(self.messages) > max_history else self.messages
        
        # Format for LLM API
        formatted = []
        for msg in recent_messages:
            formatted_msg = {
                "role": msg["role"],
                "content": msg["content"]
            }
            if "function_call" in msg:
                formatted_msg["function_call"] = msg["function_call"]
            formatted.append(formatted_msg)
        
        return formatted
    
    def update_context(self, key: str, value: Any):
        """Update context metadata"""
        self.context_data[key] = value
        self.metadata["last_updated"] = datetime.now().isoformat()
    
    def get_context_summary(self) -> str:
        """Get a summary of the conversation context"""
        summary = f"Session: {self.session_id}\n"
        summary += f"Messages: {len(self.messages)}\n"
        summary += f"Turns: {self.metadata['turn_count']}\n"
        
        if self.context_data:
            summary += f"Context: {json.dumps(self.context_data, indent=2)}\n"
        
        return summary
    
    def clear_history(self):
        """Clear conversation history but keep metadata"""
        self.messages = []
        self.metadata["turn_count"] = 0
        self.metadata["last_updated"] = datetime.now().isoformat()


class MCPManager:
    """Manages multiple conversation contexts"""
    
    def __init__(self):
        self.contexts: Dict[str, ConversationContext] = {}
    
    def get_or_create_context(self, session_id: str) -> ConversationContext:
        """Get existing context or create new one"""
        if session_id not in self.contexts:
            self.contexts[session_id] = ConversationContext(session_id)
        return self.contexts[session_id]
    
    def delete_context(self, session_id: str):
        """Delete a conversation context"""
        if session_id in self.contexts:
            del self.contexts[session_id]
    
    def get_active_sessions(self) -> List[str]:
        """Get list of active session IDs"""
        return list(self.contexts.keys())
    
    def cleanup_old_sessions(self, max_age_hours: int = 24):
        """Remove sessions older than max_age_hours"""
        from datetime import timedelta
        
        current_time = datetime.now()
        sessions_to_delete = []
        
        for session_id, context in self.contexts.items():
            last_updated = datetime.fromisoformat(context.metadata["last_updated"])
            age = current_time - last_updated
            
            if age > timedelta(hours=max_age_hours):
                sessions_to_delete.append(session_id)
        
        for session_id in sessions_to_delete:
            self.delete_context(session_id)
        
        return len(sessions_to_delete)


# Global MCP manager instance
mcp_manager = MCPManager()
