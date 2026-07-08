from __future__ import annotations

import pytest
from agent.hermes import Hermes
from agent.planner import Planner
from agent.memory import Memory
from agent.tool_registry import ToolRegistry


def test_planner_intent_resume():
    planner = Planner()
    assert planner.decide("my resume") == "resume"
    assert planner.decide("analyze my cv") == "resume"


def test_planner_intent_jobs():
    planner = Planner()
    assert planner.decide("find me jobs") == "jobs"
    assert planner.decide("job search") == "jobs"


def test_planner_intent_email():
    planner = Planner()
    assert planner.decide("email") == "email"


def test_planner_intent_interview():
    planner = Planner()
    assert planner.decide("interview prep") == "interview"


def test_planner_intent_chat():
    planner = Planner()
    assert planner.decide("hello") == "chat"
    assert planner.decide("random text") == "chat"


def test_memory():
    memory = Memory()
    memory.remember("key1", "value1")
    assert memory.recall("key1") == "value1"
    assert memory.recall("key2") is None


def test_registry():
    registry = ToolRegistry()
    registry.register("test_tool", "test_value")
    assert registry.get("test_tool") == "test_value"
    assert registry.get("missing") is None


def test_parse_skills():
    from database.crud import parse_skills

    assert parse_skills("['Python', 'SQL']") == ["Python", "SQL"]
    assert parse_skills("Python, SQL, FastAPI") == ["Python", "SQL", "FastAPI"]
    assert parse_skills("") == []


def test_hermes_initialization():
    hermes = Hermes()
    assert hermes.llm is not None
    assert hermes.memory is not None
    assert hermes.planner is not None
    assert hermes.registry is not None


def test_hermes_ask():
    hermes = Hermes()
    response = hermes.ask("Hello Hermes")
    assert response is not None
    assert len(response) > 0
