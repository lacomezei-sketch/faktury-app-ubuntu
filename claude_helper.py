#!/usr/bin/env python3
import os
from anthropic import Anthropic

client = Anthropic()
conversation_history = []

def chat_with_claude():
    print("Claude Code Helper - Type 'exit' to quit")
    print("=" * 50)
    
    while True:
        user_input = input("\nYou: ").strip()
        if user_input.lower() == 'exit':
            break
        
        conversation_history.append({
            "role": "user",
            "content": user_input
        })
        
        response = client.messages.create(
            model="claude-opus-4-1",
            max_tokens=4096,
            system="You are a helpful coding assistant. Help the user develop their project on Raspberry Pi.",
            messages=conversation_history
        )
        
        assistant_message = response.content[0].text
        conversation_history.append({
            "role": "assistant",
            "content": assistant_message
        })
        
        print(f"\nClaude: {assistant_message}")

if __name__ == "__main__":
    chat_with_claude()
