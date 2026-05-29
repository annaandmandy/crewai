from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew as crew_method, task
from crewai.agents.agent_builder.base_agent import BaseAgent


@CrewBase
class Researchgroup():
    """Researchgroup crew"""

    agents: list[BaseAgent]
    tasks: list[Task]

    @agent
    def paper_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config['paper_analyst'], # type: ignore[index]
            verbose=True
        )

    @agent
    def news_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config['news_analyst'], # type: ignore[index]
            verbose=True
        )

    @agent
    def translator(self) -> Agent:
        return Agent(
            config=self.agents_config['translator'], # type: ignore[index]
            verbose=True
        )

    @task
    def research_report_task(self) -> Task:
        return Task(
            config=self.tasks_config['research_report_task'], # type: ignore[index]
        )

    @task
    def news_report_task(self) -> Task:
        return Task(
            config=self.tasks_config['news_report_task'], # type: ignore[index]
        )

    @task
    def translate_research_task(self) -> Task:
        return Task(
            config=self.tasks_config['translate_research_task'], # type: ignore[index]
        )

    @task
    def translate_news_task(self) -> Task:
        return Task(
            config=self.tasks_config['translate_news_task'], # type: ignore[index]
        )

    @crew_method
    def crew(self) -> Crew:
        """Creates the Researchgroup crew"""
        return Crew(
            agents=[self.paper_analyst(), self.news_analyst()],
            tasks=[self.research_report_task(), self.news_report_task()],
            process=Process.sequential,
            verbose=True,
        )

    @crew_method
    def translation_crew(self) -> Crew:
        """Creates the translation crew"""
        return Crew(
            agents=[self.translator()],
            tasks=[self.translate_research_task(), self.translate_news_task()],
            process=Process.sequential,
            verbose=True,
        )
