"""
Conversational Interface for Hemist AI Agents
Provides interactive chat-based research and content creation
"""

import asyncio
import json
from typing import Dict, List, Optional, Any
import structlog
from datetime import datetime
import os
from rich.console import Console
from rich.prompt import Prompt, Confirm
from rich.panel import Panel
from rich.markdown import Markdown

logger = structlog.get_logger()
console = Console()

from app.core.workflow_orchestrator import WorkflowOrchestrator
from app.agents.researcher.research_agent import ResearchAgent
from app.agents.writer.writer_agent import WriterAgent
from app.agents.editor.editor_agent import EditorAgent
from app.database.connection import get_db_session

class ConversationalInterface:
    """Interactive chat interface for research and content creation"""
    
    def __init__(self):
        self.workflow_orchestrator = None
        self.current_topic = None
        self.research_data = None
        self.article_draft = None
        self.final_article = None
        
    async def initialize(self):
        """Initialize the conversational interface"""
        console.print(Panel.fit(
            "[bold blue]🤖 Hemist AI Research Assistant[/bold blue]\n"
            "Your intelligent research and content creation partner",
            border_style="blue"
        ))
        
        # Initialize database and orchestrator
        # get_db_session returns an async generator, so use async with
        async with get_db_session() as db_session:
            self.workflow_orchestrator = WorkflowOrchestrator(db_session)
        
        console.print("\n[green]✅ System initialized successfully![/green]")
        
    async def start_conversation(self):
        """Start the interactive conversation loop"""
        await self.initialize()
        
        while True:
            console.print("\n" + "="*60)
            console.print("[bold yellow]What would you like to research today?[/bold yellow]")
            
            # Get research topic
            topic = Prompt.ask("\n[bold]Enter your research topic[/bold]")
            if not topic or topic.lower() in ['quit', 'exit', 'q']:
                break
                
            await self.conduct_research_flow(topic)
            
            # Ask if user wants to continue
            if not Confirm.ask("\n[bold]Would you like to research another topic?[/bold]"):
                break
                
        console.print("\n[green]Thank you for using Hemist AI! Goodbye![/green]")
        
    async def conduct_research_flow(self, topic: str):
        """Complete research and writing flow with user interaction"""
        self.current_topic = topic
        
        console.print(f"\n[bold blue]🔍 Initializing research for: {topic}[/bold blue]")

        # Phase 1: Ask clarifying questions
        refined_query = await self.ask_clarifying_questions(topic)
        
        # Phase 2: Research Options
        console.print(f"\n[bold blue]🔍 Researching based on your input...[/bold blue]")
        
        # Generate research options
        research_options = await self.generate_research_options(refined_query)
        
        console.print("\n[bold]📋 Research Options:[/bold]")
        for i, option in enumerate(research_options, 1):
            console.print(Panel(
                f"[bold]{i}. {option['title']}[/bold]\n\n{option['description']}\n\n"
                f"[dim]Focus: {', '.join(option['keywords'])}[/dim]",
                title=f"Option {i}",
                border_style="cyan"
            ))
        
        # Let user choose research direction
        choice = Prompt.ask(
            "\n[bold]Choose research direction (1-{})[/bold]".format(len(research_options)),
            choices=[str(i) for i in range(1, len(research_options) + 1)],
            default="1"
        )
        
        selected_option = research_options[int(choice) - 1]
        
        # Phase 3: Conduct Research
        console.print(f"\n[bold green]🔬 Conducting research: {selected_option['title']}[/bold green]")
        
        with console.status("[bold green]Researching...[/bold green]"):
            self.research_data = await self.perform_research(selected_option)
        
        # Show research summary
        console.print("\n[bold]📊 Research Summary:[/bold]")
        console.print(Panel(
            f"Sources found: {len(self.research_data.get('sources', []))}\n"
            f"Key findings: {len(self.research_data.get('key_points', []))}\n"
            f"Research focus: {', '.join(selected_option['keywords'])}",
            title="Research Complete",
            border_style="green"
        ))
        
        # Phase 4: Article Structure Options
        console.print("\n[bold yellow]📝 Article Structure Options:[/bold yellow]")
        
        structure_options = await self.generate_article_structures(selected_option)
        
        for i, structure in enumerate(structure_options, 1):
            console.print(Panel(
                f"[bold]{structure['title']}[/bold]\n\n"
                f"{structure['description']}\n\n"
                f"[dim]Sections: {', '.join(structure['sections'])}[/dim]",
                title=f"Structure {i}",
                border_style="yellow"
            ))
        
        structure_choice = Prompt.ask(
            "\n[bold]Choose article structure (1-{})[/bold]".format(len(structure_options)),
            choices=[str(i) for i in range(1, len(structure_options) + 1)],
            default="1"
        )
        
        selected_structure = structure_options[int(structure_choice) - 1]
        
        # Phase 5: Generate Article Draft
        console.print(f"\n[bold magenta]✍️ Writing article: {selected_structure['title']}[/bold magenta]")
        
        with console.status("[bold magenta]Writing...[/bold magenta]"):
            self.article_draft = await self.write_article(
                selected_option, 
                selected_structure, 
                self.research_data
            )
        
        # Phase 6: Review and Edit
        console.print("\n[bold]📄 Article Draft:[/bold]")
        console.print(Panel(
            Markdown(self.article_draft['content'][:1000] + "..."),
            title="Draft Preview",
            border_style="magenta"
        ))
        
        # Get user feedback
        console.print("\n[bold]🔧 Editing Options:[/bold]")
        console.print("1. Approve and finalize")
        console.print("2. Request specific changes")
        console.print("3. Rewrite with different tone")
        console.print("4. Cancel")
        
        edit_choice = Prompt.ask(
            "\n[bold]Choose action[/bold]",
            choices=["1", "2", "3", "4"],
            default="1"
        )
        
        if edit_choice == "1":
            self.final_article = self.article_draft
            console.print("\n[bold green]✅ Article approved and finalized![/bold green]")
            await self.save_article(self.final_article)
            
        elif edit_choice == "2":
            changes = Prompt.ask("\n[bold]Describe the changes needed[/bold]")
            self.final_article = await self.edit_article(self.article_draft, changes)
            await self.save_article(self.final_article)
            
        elif edit_choice == "3":
            tone = Prompt.ask("\n[bold]Choose tone[/bold]", choices=["professional", "casual", "academic", "journalistic"])
            self.final_article = await self.rewrite_article(self.article_draft, tone)
            await self.save_article(self.final_article)
            
        else:
            console.print("\n[yellow]Article cancelled.[/yellow]")

    async def ask_clarifying_questions(self, topic: str) -> Dict[str, Any]:
        """Ask clarifying questions to refine the research topic."""
        console.print("\n[bold cyan]To provide the best results, I need to ask a few clarifying questions.[/bold cyan]")
        
        # In a real implementation, an agent would generate these questions dynamically.
        questions = [
            "What specific date range are you interested in (e.g., last 5 years, 2020-2023)?",
            "Are there any specific people, companies, or products to focus on or exclude?",
            "What is the intended audience for this research (e.g., technical, general, academic)?",
            "What is the desired length of the final article (e.g., short summary, detailed report)?"
        ]
        
        answers = {"initial_topic": topic}
        for question in questions:
            answer = Prompt.ask(f"\n[bold]{question}[/bold] (press Enter to skip)")
            if answer.strip():
                answers[question] = answer.strip()
        
        console.print("\n[green]✅ Thank you! I have a much clearer understanding now.[/green]")
        return answers

    async def generate_research_options(self, refined_query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate research angle options for the topic"""
        # This would use the research agent to generate options based on the refined query
        console.print(f"\n[dim]Generating options based on: {refined_query}[/dim]")
        return [
            {
                "title": "Comprehensive Overview",
                "description": "A broad analysis covering all major aspects of the topic",
                "keywords": ["overview", "analysis", "trends", "impact"]
            },
            {
                "title": "Technical Deep Dive",
                "description": "Focus on technical details and implementation aspects",
                "keywords": ["technical", "implementation", "architecture", "details"]
            },
            {
                "title": "Future Implications",
                "description": "Explore future trends and potential developments",
                "keywords": ["future", "predictions", "trends", "implications"]
            }
        ]
        
    async def perform_research(self, option: Dict[str, Any]) -> Dict[str, Any]:
        """Perform actual research based on selected option"""
        # This would use the research agent
        return {
            "sources": ["Source 1", "Source 2", "Source 3"],
            "key_points": ["Point 1", "Point 2", "Point 3"],
            "data": "Research data..."
        }
        
    async def generate_article_structures(self, option: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate article structure options"""
        return [
            {
                "title": "Standard Blog Post",
                "description": "Introduction, main content, and conclusion",
                "sections": ["Introduction", "Main Content", "Conclusion"]
            },
            {
                "title": "Listicle Format",
                "description": "Numbered list with detailed explanations",
                "sections": ["Introduction", "Top 10 List", "Conclusion"]
            },
            {
                "title": "Case Study",
                "description": "In-depth analysis with examples",
                "sections": ["Introduction", "Case Analysis", "Results", "Conclusion"]
            }
        ]
        
    async def write_article(self, option: Dict, structure: Dict, research: Dict) -> Dict[str, Any]:
        """Write the article based on research and structure"""
        # This would use the writer agent
        return {
            "title": f"Research on {self.current_topic}",
            "content": f"# {self.current_topic}\n\nBased on extensive research...",
            "metadata": {
                "topic": self.current_topic,
                "structure": structure['title'],
                "research_option": option['title']
            }
        }
        
    async def edit_article(self, draft: Dict[str, Any], changes: str) -> Dict[str, Any]:
        """Edit article based on user feedback"""
        # This would use the editor agent
        return {
            **draft,
            "content": f"{draft['content']}\n\n[Edited based on: {changes}]",
            "edited": True
        }
        
    async def rewrite_article(self, draft: Dict[str, Any], tone: str) -> Dict[str, Any]:
        """Rewrite article with different tone"""
        # This would use the writer agent with tone parameter
        return {
            **draft,
            "content": f"# {draft['title']} ({tone.title()} Tone)\n\nRewritten content...",
            "tone": tone
        }
        
    async def save_article(self, article: Dict[str, Any]):
        """Save the final article to a file."""
        console.print("\n[bold blue]💾 Save Options:[/bold blue]")
        
        filename = article['title'].lower().replace(' ', '_').replace('/', '_')
        filename = "".join(c for c in filename if c.isalnum() or c in ('_', '-'))
        
        # Ask for format
        format_choice = Prompt.ask(
            "\n[bold]Choose output format[/bold]",
            choices=["md", "txt"],
            default="md"
        )
        
        final_filename = f"output/{filename}.{format_choice}"
        
        # Ensure output directory exists
        os.makedirs("output", exist_ok=True)
        
        with open(final_filename, "w", encoding="utf-8") as f:
            f.write(f"# {article['title']}\n\n")
            f.write(article['content'])
            
        console.print(f"\n[green]✅ Article saved to: {final_filename}[/green]")

async def main():
    """Main entry point for conversational interface"""
    interface = ConversationalInterface()
    await interface.start_conversation()

if __name__ == "__main__":
    asyncio.run(main())
