"""
AI Integration services for severity prediction.
"""

import json
import logging
import requests
from typing import Optional, Dict, Any
from django.conf import settings
from openai import OpenAI

logger = logging.getLogger(__name__)


class AIService:
    """
    Service class for AI-powered ticket severity prediction.
    """
    
    SEVERITY_LEVELS = ['easy', 'low', 'medium', 'high', 'very_high']
    
    def __init__(self):
        self.provider = getattr(settings, 'AI_PROVIDER', 'openai')
        self.openai_api_key = getattr(settings, 'OPENAI_API_KEY', '')
        self.together_api_key = getattr(settings, 'TOGETHER_AI_API_KEY', '')
    
    def predict_severity(self, title: str, description: str) -> str:
        """
        Predict ticket severity based on title and description.
        
        Args:
            title: Ticket title
            description: Ticket description
            
        Returns:
            Predicted severity level
        """
        try:
            if self.provider == 'openai' and self.openai_api_key:
                return self._predict_with_openai(title, description)
            elif self.provider == 'together' and self.together_api_key:
                return self._predict_with_together(title, description)
            else:
                logger.warning("No AI provider configured, using fallback")
                return self._fallback_prediction(title, description)
        except Exception as e:
            logger.error(f"AI prediction failed: {str(e)}")
            return self._fallback_prediction(title, description)
    
    def _predict_with_openai(self, title: str, description: str) -> str:
        """
        Use OpenAI API for severity prediction.
        """
        client = OpenAI(api_key=self.openai_api_key)
        
        prompt = self._create_prompt(title, description)
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert IT support ticket classifier. Analyze the ticket and respond with only one word: the severity level."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            max_tokens=10,
            temperature=0.1
        )
        
        predicted_severity = response.choices[0].message.content.strip().lower()
        return self._validate_severity(predicted_severity)
    
    def _predict_with_together(self, title: str, description: str) -> str:
        """
        Use Together AI API for severity prediction.
        """
        url = "https://api.together.xyz/inference"
        
        prompt = self._create_prompt(title, description)
        
        headers = {
            "Authorization": f"Bearer {self.together_api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": "togethercomputer/llama-2-7b-chat",
            "prompt": prompt,
            "max_tokens": 10,
            "temperature": 0.1,
            "stop": ["\n"]
        }
        
        response = requests.post(url, headers=headers, json=data, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        predicted_severity = result.get('output', {}).get('choices', [{}])[0].get('text', '').strip().lower()
        
        return self._validate_severity(predicted_severity)
    
    def _create_prompt(self, title: str, description: str) -> str:
        """
        Create a prompt for AI severity prediction.
        """
        return f"""
Analyze this IT support ticket and classify its severity level.

Title: {title}
Description: {description}

Severity Levels:
- easy: Simple tasks, documentation requests, minor cosmetic issues
- low: Non-critical issues that don't affect core functionality
- medium: Issues affecting some functionality but with workarounds available
- high: Critical issues affecting core functionality or multiple users
- very_high: System-wide outages, security breaches, data loss scenarios

Consider factors like:
- Impact on business operations
- Number of users affected
- Urgency of resolution needed
- Technical complexity
- Security implications

Respond with only the severity level (easy, low, medium, high, or very_high):
"""
    
    def _validate_severity(self, predicted_severity: str) -> str:
        """
        Validate and normalize the predicted severity.
        """
        # Clean up the response
        predicted_severity = predicted_severity.lower().strip()
        
        # Handle common variations
        severity_mapping = {
            'very high': 'very_high',
            'veryhigh': 'very_high',
            'critical': 'very_high',
            'urgent': 'high',
            'normal': 'medium',
            'minor': 'low',
            'trivial': 'easy',
            'simple': 'easy'
        }
        
        predicted_severity = severity_mapping.get(predicted_severity, predicted_severity)
        
        # Validate against allowed levels
        if predicted_severity in self.SEVERITY_LEVELS:
            return predicted_severity
        
        # If prediction is invalid, use fallback
        logger.warning(f"Invalid severity prediction: {predicted_severity}, using fallback")
        return self._fallback_prediction("", "")
    
    def _fallback_prediction(self, title: str, description: str) -> str:
        """
        Fallback prediction based on simple keyword analysis.
        """
        text = f"{title} {description}".lower()
        
        # High priority keywords
        high_priority_keywords = [
            'urgent', 'critical', 'emergency', 'outage', 'down', 'broken',
            'security', 'breach', 'hack', 'virus', 'malware', 'data loss',
            'system failure', 'server down', 'network down', 'production'
        ]
        
        # Medium priority keywords
        medium_priority_keywords = [
            'error', 'bug', 'issue', 'problem', 'not working', 'slow',
            'performance', 'timeout', 'crash', 'freeze'
        ]
        
        # Low priority keywords
        low_priority_keywords = [
            'question', 'help', 'how to', 'request', 'feature',
            'enhancement', 'documentation', 'training'
        ]
        
        # Easy priority keywords
        easy_priority_keywords = [
            'password reset', 'account unlock', 'access request',
            'information', 'clarification', 'minor', 'cosmetic'
        ]
        
        # Check for keywords in order of priority
        for keyword in high_priority_keywords:
            if keyword in text:
                return 'very_high'
        
        for keyword in medium_priority_keywords:
            if keyword in text:
                return 'high'
        
        for keyword in low_priority_keywords:
            if keyword in text:
                return 'low'
        
        for keyword in easy_priority_keywords:
            if keyword in text:
                return 'easy'
        
        # Default to medium if no keywords match
        return 'medium'


# Global service instance
ai_service = AIService()
