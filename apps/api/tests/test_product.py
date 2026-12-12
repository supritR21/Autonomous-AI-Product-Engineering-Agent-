from uuid import uuid4

import pytest
from fastapi import HTTPException
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app import main, product
from app.database import Base
from app.models import (EngineeringTicket, Issue, Membership, Message, Organisation, PRDVersion,
                        RequirementConflict, StakeholderRequirement, WorkflowRun)


def make_db(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(product, "SessionLocal", sessions)
    issue_id, run_id = str(uuid4()), str(uuid4())
    with sessions.begin() as db:
        db.add(Organisation(id=1, name="Demo"))
        db.add(Membership(organisation_id=1, user_id="pm", role="product_manager"))
        db.add(Membership(organisation_id=1, user_id="stakeholder", role="business_user"))
        db.add(Issue(id=issue_id, organisation_id=1, title="Agent productivity",
                     description="Improve productivity", status="classified", classification="enhancement",
                     created_by="stakeholder"))
        db.add(WorkflowRun(id=run_id, issue_id=issue_id, status="running", thread_id=issue_id))
    return sessions, issue_id, run_id


def prd_for(requirement_ids):
    return product.PRDContent(business_problem="Agents cannot understand productivity outcomes",
        objectives=["Make the metric understandable"], affected_users=["Collection agents"],
        functional_requirements=[product.FunctionalRequirement(description="Show productive calls by agent",
            source_requirement_ids=requirement_ids)],
        non_functional_requirements=["Load within two seconds"],
        alternatives=["Use a report instead of dashboard"],
        acceptance_criteria=["Agents see the correct count"],
        success_metrics=[product.SuccessMetric(name="Metric comprehension", target="90%",
                                               measurement="Survey after launch")],
        risks=["Historic counts may differ"], edge_cases=["No calls in period"],
        dependencies=["Call outcome data"], unanswered_questions=[])


@pytest.mark.parametrize("phrase", [
    "Make agent productivity better",
    "Improve collector output numbers",
    "We need a fair performance metric for agents",
])
def test_ambiguous_requirement_asks_then_drafts_without_fixed_question(monkeypatch, phrase):
    sessions, issue_id, run_id = make_db(monkeypatch)
    message_id = str(uuid4())
    with sessions.begin() as db:
        db.add(Message(id=message_id, issue_id=issue_id, sender_id="stakeholder", role="user", content=phrase))
    calls = []
    def decide(issue, requirements, policies, conflicts):
        calls.append(len(requirements))
        if len(requirements) == 1:
            return product.ProductDecision(action="ask_question", question="Which agent outcome should count?",
                conflicts=[], prd=None, reasoning="Metric definition is missing")
        return product.ProductDecision(action="draft", question=None, conflicts=[],
            prd=prd_for([r.id for r in requirements]), reasoning="Clarified outcomes")
    monkeypatch.setattr(product, "product_decision", decide)
    graph = product.build_product_graph(InMemorySaver())
    config = {"configurable": {"thread_id": issue_id}}
    first = graph.invoke({"issue_id": issue_id, "organisation_id": 1, "actor_id": "stakeholder",
        "run_id": run_id, "conversation": [{"id": message_id, "role": "user", "content": phrase}]}, config)
    assert first["__interrupt__"]
    assert graph.get_state(config).values["question"] == "Which agent outcome should count?"
    answer_id = str(uuid4())
    with sessions.begin() as db:
        db.add(Message(id=answer_id, issue_id=issue_id, sender_id="stakeholder", role="user",
                       content="Count completed calls only"))
    result = graph.invoke(Command(resume={"id": answer_id, "role": "user",
                                          "content": "Count completed calls only"}), config)
    assert result["product_status"] == "prd_draft"
    with sessions() as db:
        assert len(db.scalars(select(StakeholderRequirement).where(
            StakeholderRequirement.issue_id == issue_id)).all()) == 2
        assert db.scalar(select(PRDVersion).where(PRDVersion.issue_id == issue_id)).content["affected_users"] == ["Collection agents"]
    assert calls == [1, 2]


@pytest.mark.parametrize("second", [
    "Only completed calls should count toward productivity",
    "Exclude attempted calls; successful outcomes are productive",
])
def test_conflicting_stakeholders_are_preserved_and_need_authorised_decision(monkeypatch, second):
    sessions, issue_id, run_id = make_db(monkeypatch)
    with sessions.begin() as db:
        db.add(Message(id=str(uuid4()), issue_id=issue_id, sender_id="stakeholder", role="user",
                       content="Count all attempted calls as productive"))
        db.add(Message(id=str(uuid4()), issue_id=issue_id, sender_id="pm", role="user", content=second))
    def decide(issue, requirements, policies, conflicts):
        return product.ProductDecision(action="conflict", question=None, prd=None,
            conflicts=[product.ConflictSuggestion(requirement_ids=[r.id for r in requirements],
                policy_record_ids=[], explanation="Stakeholders disagree on attempted call counting")],
            reasoning="Needs product decision")
    monkeypatch.setattr(product, "product_decision", decide)
    result = product.build_product_graph().invoke({"issue_id": issue_id, "organisation_id": 1,
        "actor_id": "pm", "run_id": run_id, "conversation": []})
    assert result["product_status"] == "awaiting_conflict_decision"
    with sessions() as db:
        conflict = db.scalar(select(RequirementConflict).where(RequirementConflict.issue_id == issue_id))
        assert len(conflict.requirement_ids) == 2
        assert len(db.scalars(select(StakeholderRequirement).where(
            StakeholderRequirement.issue_id == issue_id)).all()) == 2
        body = main.ConflictDecisionIn(decision="Use successful calls for the first release",
                                       chosen_requirement_ids=[conflict.requirement_ids[1]])
        with pytest.raises(HTTPException) as denied:
            main.decide_conflict(1, issue_id, conflict.id, body, user_id="stakeholder", db=db)
        assert denied.value.status_code == 403
        main.decide_conflict(1, issue_id, conflict.id, body, user_id="pm", db=db)
        assert conflict.status == "resolved"
        with pytest.raises(ValueError, match="authorised requirement decision"):
            product.make_prd_version(db, db.get(Issue, issue_id),
                prd_for([conflict.requirement_ids[0]]).model_dump(), "agent")
        product.make_prd_version(db, db.get(Issue, issue_id),
            prd_for([conflict.requirement_ids[1]]).model_dump(), "pm")
    with sessions() as db:
        with pytest.raises(HTTPException) as duplicate:
            main.decide_conflict(1, issue_id, conflict.id, body, user_id="pm", db=db)
        assert duplicate.value.status_code == 409


def test_new_requirement_invalidates_approval_and_tickets(monkeypatch):
    sessions, issue_id, run_id = make_db(monkeypatch)
    with sessions.begin() as db:
        requirement = StakeholderRequirement(id=str(uuid4()), organisation_id=1, issue_id=issue_id,
            stakeholder_id="stakeholder", content="Show completed calls")
        db.add(requirement)
    with sessions.begin() as db:
        issue = db.get(Issue, issue_id)
        version = product.make_prd_version(db, issue, prd_for([requirement.id]).model_dump(), "agent")
        db.flush()
        with pytest.raises(ValueError, match="approval"):
            product.create_tickets(db, version)
        product.approve_prd(db, version, "pm", "approved")
        db.flush()
        assert product.prd_is_approved(db, version)
        ticket = EngineeringTicket(id=str(uuid4()), organisation_id=1, issue_id=issue_id,
            prd_version_id=version.id, title="Build metric", description="Display completed count",
            acceptance_criteria=["Correct count"], dependencies=[], requirement_ids=[requirement.id], status="open")
        db.add(ticket)
    with sessions.begin() as db:
        db.add(StakeholderRequirement(id=str(uuid4()), organisation_id=1, issue_id=issue_id,
            stakeholder_id="stakeholder", content="Support a mobile layout"))
    with sessions.begin() as db:
        old = db.get(PRDVersion, version.id)
        assert not product.prd_is_approved(db, old)
        new_ids = [r.id for r in product.current_requirements(db, issue_id)]
        newer = product.make_prd_version(db, db.get(Issue, issue_id),
            prd_for(new_ids).model_dump(), "pm")
        assert newer.version_number == 2
        assert old.content["business_problem"] == newer.content["business_problem"]
        assert db.get(EngineeringTicket, ticket.id).status == "needs_review"


def test_ticket_generation_requires_approval_and_cites_requirements(monkeypatch):
    sessions, issue_id, _ = make_db(monkeypatch)
    with sessions.begin() as db:
        requirement = StakeholderRequirement(id=str(uuid4()), organisation_id=1, issue_id=issue_id,
            stakeholder_id="stakeholder", content="Support a dashboard metric")
        db.add(requirement)
    with sessions.begin() as db:
        version = product.make_prd_version(db, db.get(Issue, issue_id),
            prd_for([requirement.id]).model_dump(), "agent")
        db.flush()
        product.approve_prd(db, version, "pm", "approved")
    monkeypatch.setattr(product, "suggest_tickets", lambda version: product.TicketBatch(tickets=[
        product.TicketSuggestion(title="Show productive calls", description="Display the completed-call count",
            acceptance_criteria=["Completed calls are shown"], dependencies=["Call outcome API"],
            source_requirement_ids=[requirement.id])]))
    with sessions.begin() as db:
        version = product.latest_prd(db, issue_id)
        first = product.create_tickets(db, version)
        db.flush()
        second = product.create_tickets(db, version)
        assert [t.id for t in first] == [t.id for t in second]
        assert first[0].requirement_ids == [requirement.id]


def test_new_message_blocks_stale_prd_approval(monkeypatch):
    sessions, issue_id, _ = make_db(monkeypatch)
    with sessions.begin() as db:
        requirement = StakeholderRequirement(id=str(uuid4()), organisation_id=1, issue_id=issue_id,
            stakeholder_id="stakeholder", content="Show completed calls")
        db.add(requirement)
    with sessions.begin() as db:
        version = product.make_prd_version(db, db.get(Issue, issue_id),
            prd_for([requirement.id]).model_dump(), "agent")
    with sessions.begin() as db:
        db.add(Message(id=str(uuid4()), issue_id=issue_id, sender_id="stakeholder", role="user",
                       content="The metric must also work on mobile"))
    with sessions() as db:
        with pytest.raises(HTTPException) as stale:
            main.review_prd(1, issue_id, version.id,
                main.PRDApprovalIn(decision="approved", content_hash=version.content_hash),
                user_id="pm", db=db)
        assert stale.value.status_code == 409
