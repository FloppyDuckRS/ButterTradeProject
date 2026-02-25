"""
🧈 ButterTrade Pro v8.0 - AI Engine
Claude API integration for intelligent stock analysis

Features:
- Stock analysis with reasoning chain
- Plain English explanations
- Context-aware responses
- Conversation memory within session
"""

import os
import json
from datetime import datetime
from typing import Optional, Dict, List, Any

# Try to import anthropic, gracefully handle if not installed
try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    print("⚠️ anthropic package not installed. Run: pip install anthropic")


class AIEngine:
    """Claude-powered AI analysis engine for ButterTrade Pro"""
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize the AI Engine with API key"""
        self.api_key = api_key or os.environ.get('ANTHROPIC_API_KEY')
        self.client = None
        self.model = "claude-sonnet-4-20250514"  # Good balance of speed/quality for real-time
        self.conversation_history: List[Dict] = []
        
        if ANTHROPIC_AVAILABLE and self.api_key:
            self.client = anthropic.Anthropic(api_key=self.api_key)
    
    def is_available(self) -> bool:
        """Check if AI is properly configured"""
        return self.client is not None
    
    def _build_stock_context(self, ticker: str, data: Dict) -> str:
        """Build comprehensive context about a stock for the AI"""
        
        context_parts = [
            f"# Stock Analysis Context for {ticker}",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            ""
        ]
        
        # Price data
        if 'quote' in data:
            q = data['quote']
            context_parts.extend([
                "## Current Price Data",
                f"- Price: ${q.get('price', 'N/A')}",
                f"- Change: {q.get('change_pct', 0):+.2f}%",
                f"- Volume: {q.get('volume', 'N/A'):,}" if isinstance(q.get('volume'), (int, float)) else f"- Volume: {q.get('volume', 'N/A')}",
                ""
            ])
        
        # 52-week data
        if 'w52' in data:
            w = data['w52']
            context_parts.extend([
                "## 52-Week Range",
                f"- High: ${w.get('high', 0):.2f}",
                f"- Low: ${w.get('low', 0):.2f}",
                f"- Current Position: {w.get('position', 50):.1f}% (0=at low, 100=at high)",
                f"- Zone: {w.get('zone', 'middle')}",
                f"- Interpretation: {w.get('interpretation', 'N/A')}",
                ""
            ])
        
        # Technical indicators
        if 'indicators' in data:
            ind = data['indicators']
            context_parts.extend([
                "## Technical Indicators",
                f"- RSI (14): {ind.get('rsi', 'N/A')}",
                f"- MACD: {ind.get('macd', 'N/A')}",
                f"- MACD Signal: {ind.get('macd_signal', 'N/A')}",
                f"- MACD Histogram: {ind.get('macd_hist', 'N/A')}",
                f"- SMA 20: ${ind.get('sma20', 0):.2f}" if ind.get('sma20') else "- SMA 20: N/A",
                f"- SMA 50: ${ind.get('sma50', 0):.2f}" if ind.get('sma50') else "- SMA 50: N/A",
                f"- SMA 200: ${ind.get('sma200', 0):.2f}" if ind.get('sma200') else "- SMA 200: N/A",
                f"- ATR (14): {ind.get('atr', 'N/A')}",
                ""
            ])
        
        # Analysis signals
        if 'signals' in data:
            bullish = [s for s in data['signals'] if s.get('type') == 'bullish']
            bearish = [s for s in data['signals'] if s.get('type') == 'bearish']
            context_parts.extend([
                "## Technical Signals",
                f"- AI Score: {data.get('score', 'N/A')}/10",
                f"- Bullish Signals ({len(bullish)}):"
            ])
            for s in bullish[:5]:
                context_parts.append(f"  • {s.get('signal', '')}: {s.get('reason', '')}")
            context_parts.append(f"- Bearish Signals ({len(bearish)}):")
            for s in bearish[:5]:
                context_parts.append(f"  • {s.get('signal', '')}: {s.get('reason', '')}")
            context_parts.append("")
        
        # Fundamentals
        if 'overview' in data and data['overview']:
            o = data['overview']
            context_parts.extend([
                "## Fundamentals",
                f"- Company: {o.get('Name', ticker)}",
                f"- Sector: {o.get('Sector', 'N/A')}",
                f"- Industry: {o.get('Industry', 'N/A')}",
                f"- Market Cap: {o.get('MarketCapitalization', 'N/A')}",
                f"- P/E Ratio: {o.get('PERatio', 'N/A')}",
                f"- Forward P/E: {o.get('ForwardPE', 'N/A')}",
                f"- PEG Ratio: {o.get('PEGRatio', 'N/A')}",
                f"- EPS: {o.get('EPS', 'N/A')}",
                f"- Dividend Yield: {o.get('DividendYield', 'N/A')}",
                f"- Profit Margin: {o.get('ProfitMargin', 'N/A')}",
                f"- ROE: {o.get('ReturnOnEquityTTM', 'N/A')}",
                ""
            ])
        
        # Valuation context
        if 'pe_data' in data and data['pe_data']:
            pe = data['pe_data']
            context_parts.extend([
                "## Valuation Context",
                f"- Current P/E: {pe.get('current_pe', 'N/A')}",
                f"- 2-Year Average P/E: {pe.get('avg_pe', 'N/A')}",
                f"- Sector Average P/E: {pe.get('sector_avg', 'N/A')}",
                f"- Valuation Verdict: {pe.get('valuation_verdict', 'N/A').upper()}",
                f"- Context: {pe.get('verdict_text', 'N/A')}",
                ""
            ])
        
        # Seasonality
        if 'seasonality' in data and data['seasonality']:
            s = data['seasonality']
            context_parts.extend([
                "## Seasonality",
                f"- Current Month Signal: {s.get('signal', 'N/A').upper()}",
                f"- Context: {s.get('signal_text', 'N/A')}",
                ""
            ])
            if s.get('current_month'):
                context_parts.append(f"- Historical Avg Return This Month: {s['current_month'].get('avg_return', 0):+.1f}%")
        
        return "\n".join(context_parts)
    
    def analyze_stock(self, ticker: str, data: Dict, question: Optional[str] = None) -> Dict:
        """
        Perform comprehensive AI analysis of a stock.
        
        Args:
            ticker: Stock symbol
            data: Dictionary containing quote, indicators, signals, overview, etc.
            question: Optional specific question to answer
        
        Returns:
            Dictionary with 'analysis', 'reasoning', 'recommendation', 'confidence'
        """
        if not self.is_available():
            return {
                'success': False,
                'error': 'AI not configured. Please add your Anthropic API key.',
                'analysis': None
            }
        
        # Build context
        context = self._build_stock_context(ticker, data)
        
        # Build prompt
        if question:
            user_prompt = f"""Based on the following stock data for {ticker}, please answer this question:

{question}

{context}

Please provide:
1. A direct answer to the question
2. Your reasoning based on the data
3. Any important caveats or considerations"""
        else:
            user_prompt = f"""Analyze {ticker} based on the following data and provide a comprehensive trading analysis:

{context}

Please provide:
1. **Summary** (2-3 sentences): Overall assessment
2. **Key Strengths** (bullet points): What looks good
3. **Key Concerns** (bullet points): What to watch out for
4. **Technical Outlook**: Based on indicators and signals
5. **Valuation Assessment**: Is it fairly priced?
6. **Recommendation**: BUY / HOLD / AVOID with confidence level (High/Medium/Low)
7. **Key Levels to Watch**: Entry points, stop loss, targets

Be specific and reference the actual numbers from the data. Be honest about uncertainties."""

        system_prompt = """You are an expert stock analyst assistant for ButterTrade Pro, a trading analysis platform. 

Your role is to:
- Provide clear, actionable stock analysis
- Explain your reasoning step by step
- Be honest about uncertainty and risks
- Never guarantee returns or make promises about future performance
- Consider both technical and fundamental factors
- Speak in a professional but accessible way

Important guidelines:
- Always include specific numbers from the data provided
- Highlight both bullish AND bearish factors
- Be conservative with recommendations when data is mixed
- Remind users this is analysis, not financial advice"""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1500,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}]
            )
            
            analysis_text = response.content[0].text
            
            # Extract recommendation if present
            recommendation = "HOLD"  # Default
            confidence = "Medium"
            
            analysis_lower = analysis_text.lower()
            if "strong buy" in analysis_lower:
                recommendation = "STRONG BUY"
                confidence = "High"
            elif "buy" in analysis_lower and "avoid" not in analysis_lower:
                recommendation = "BUY"
            elif "avoid" in analysis_lower or "sell" in analysis_lower:
                recommendation = "AVOID"
                
            if "high confidence" in analysis_lower:
                confidence = "High"
            elif "low confidence" in analysis_lower:
                confidence = "Low"
            
            return {
                'success': True,
                'analysis': analysis_text,
                'recommendation': recommendation,
                'confidence': confidence,
                'model': self.model,
                'timestamp': datetime.now().isoformat()
            }
            
        except anthropic.APIError as e:
            return {
                'success': False,
                'error': f"API Error: {str(e)}",
                'analysis': None
            }
        except Exception as e:
            return {
                'success': False,
                'error': f"Error: {str(e)}",
                'analysis': None
            }
    
    def chat(self, ticker: str, data: Dict, user_message: str) -> Dict:
        """
        Have a conversation about a stock.
        Maintains conversation history for context.
        
        Args:
            ticker: Stock symbol
            data: Stock data dictionary
            user_message: User's question or message
        
        Returns:
            Dictionary with 'response' and 'success'
        """
        if not self.is_available():
            return {
                'success': False,
                'error': 'AI not configured. Please add your Anthropic API key.',
                'response': None
            }
        
        # Build context for first message or refresh
        context = self._build_stock_context(ticker, data)
        
        system_prompt = f"""You are an expert stock analyst assistant for ButterTrade Pro. You're having a conversation about {ticker}.

Current stock data:
{context}

Guidelines:
- Be helpful, specific, and reference the data
- Keep responses concise but informative
- Be honest about limitations and risks
- This is educational analysis, not financial advice"""

        # Add user message to history
        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })
        
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=800,
                system=system_prompt,
                messages=self.conversation_history
            )
            
            assistant_message = response.content[0].text
            
            # Add assistant response to history
            self.conversation_history.append({
                "role": "assistant", 
                "content": assistant_message
            })
            
            # Keep history manageable (last 10 exchanges)
            if len(self.conversation_history) > 20:
                self.conversation_history = self.conversation_history[-20:]
            
            return {
                'success': True,
                'response': assistant_message,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'response': None
            }
    
    def clear_conversation(self):
        """Clear conversation history"""
        self.conversation_history = []
    
    def get_quick_insight(self, ticker: str, data: Dict, insight_type: str = "summary") -> Dict:
        """
        Get a quick, focused insight about a stock.
        
        Args:
            ticker: Stock symbol
            data: Stock data
            insight_type: One of 'summary', 'risks', 'entry', 'why_moving'
        
        Returns:
            Dictionary with short insight
        """
        if not self.is_available():
            return {'success': False, 'error': 'AI not configured', 'insight': None}
        
        context = self._build_stock_context(ticker, data)
        
        prompts = {
            'summary': f"In 2-3 sentences, summarize the current setup for {ticker}. Be specific with numbers.",
            'risks': f"What are the top 3 risks for {ticker} right now? Be brief and specific.",
            'entry': f"Based on the technicals, what would be a good entry strategy for {ticker}? Include specific price levels.",
            'why_moving': f"Based on the data, why might {ticker} be moving today? Consider technicals, positioning, and any notable signals."
        }
        
        user_prompt = f"""{prompts.get(insight_type, prompts['summary'])}

{context}

Keep your response under 100 words."""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=200,
                messages=[{"role": "user", "content": user_prompt}]
            )
            
            return {
                'success': True,
                'insight': response.content[0].text,
                'type': insight_type
            }
        except Exception as e:
            return {'success': False, 'error': str(e), 'insight': None}


# Singleton instance for the app
_ai_engine_instance = None

def get_ai_engine(api_key: Optional[str] = None) -> AIEngine:
    """Get or create the AI engine singleton"""
    global _ai_engine_instance
    if _ai_engine_instance is None or (api_key and _ai_engine_instance.api_key != api_key):
        _ai_engine_instance = AIEngine(api_key)
    return _ai_engine_instance
