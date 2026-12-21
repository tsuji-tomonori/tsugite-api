"""要件由来の名前付き操作列と、各操作直後に観測する期待状態。"""

from typing import Any, Final

CaseState = dict[str, Any]
CASES: Final[dict[str, list[CaseState]]] = {
    "administrators.handoverTest": [
        {
            "caller": "",
            "first": True,
            "grant": False,
            "outcome": "idle",
            "project": "supply",
            "second": False,
            "target": "",
        },
        {
            "caller": "first",
            "first": True,
            "grant": False,
            "outcome": "conflict",
            "project": "supply",
            "second": False,
            "target": "first",
        },
        {
            "caller": "second",
            "first": True,
            "grant": True,
            "outcome": "forbidden",
            "project": "supply",
            "second": False,
            "target": "second",
        },
        {
            "caller": "first",
            "first": True,
            "grant": True,
            "outcome": "allowed",
            "project": "supply",
            "second": True,
            "target": "second",
        },
        {
            "caller": "first",
            "first": True,
            "grant": True,
            "outcome": "allowed",
            "project": "supply",
            "second": True,
            "target": "second",
        },
        {
            "caller": "second",
            "first": False,
            "grant": False,
            "outcome": "allowed",
            "project": "supply",
            "second": True,
            "target": "first",
        },
        {
            "caller": "first",
            "first": False,
            "grant": False,
            "outcome": "forbidden",
            "project": "supply",
            "second": True,
            "target": "second",
        },
        {
            "caller": "second",
            "first": False,
            "grant": False,
            "outcome": "conflict",
            "project": "supply",
            "second": True,
            "target": "second",
        },
    ],
    "approvalflow.firstThenJoinTest": [
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": -1,
            "outcome": "idle",
            "required": True,
            "second": False,
        },
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": -1,
            "outcome": "idle",
            "required": True,
            "second": False,
        },
        {
            "applicant": False,
            "finished": False,
            "first": True,
            "node": 0,
            "outcome": "allowed",
            "required": True,
            "second": False,
        },
        {
            "applicant": False,
            "finished": False,
            "first": True,
            "node": 2,
            "outcome": "forbidden",
            "required": True,
            "second": False,
        },
        {
            "applicant": False,
            "finished": False,
            "first": True,
            "node": 1,
            "outcome": "allowed",
            "required": True,
            "second": True,
        },
        {
            "applicant": False,
            "finished": True,
            "first": True,
            "node": 2,
            "outcome": "allowed",
            "required": True,
            "second": True,
        },
    ],
    "approvalflow.joinTest": [
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": -1,
            "outcome": "idle",
            "required": True,
            "second": False,
        },
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": -1,
            "outcome": "idle",
            "required": True,
            "second": False,
        },
        {
            "applicant": True,
            "finished": False,
            "first": False,
            "node": 1,
            "outcome": "forbidden",
            "required": True,
            "second": False,
        },
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": 1,
            "outcome": "allowed",
            "required": True,
            "second": True,
        },
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": 1,
            "outcome": "forbidden",
            "required": True,
            "second": True,
        },
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": 2,
            "outcome": "forbidden",
            "required": True,
            "second": True,
        },
        {
            "applicant": False,
            "finished": False,
            "first": True,
            "node": 0,
            "outcome": "allowed",
            "required": True,
            "second": True,
        },
        {
            "applicant": False,
            "finished": True,
            "first": True,
            "node": 2,
            "outcome": "allowed",
            "required": True,
            "second": True,
        },
    ],
    "approvalflow.skipTest": [
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": -1,
            "outcome": "idle",
            "required": True,
            "second": False,
        },
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": -1,
            "outcome": "idle",
            "required": False,
            "second": False,
        },
        {
            "applicant": False,
            "finished": False,
            "first": False,
            "node": 1,
            "outcome": "forbidden",
            "required": False,
            "second": False,
        },
        {
            "applicant": False,
            "finished": False,
            "first": True,
            "node": 0,
            "outcome": "allowed",
            "required": False,
            "second": False,
        },
        {
            "applicant": False,
            "finished": True,
            "first": True,
            "node": 2,
            "outcome": "allowed",
            "required": False,
            "second": False,
        },
    ],
    "audience.visibilityTest": [
        {
            "sources": {
                "#set": [],
            },
            "visible": False,
        },
        {
            "sources": {
                "#set": [
                    "public",
                ],
            },
            "visible": True,
        },
        {
            "sources": {
                "#set": [],
            },
            "visible": False,
        },
        {
            "sources": {
                "#set": [
                    "owner",
                ],
            },
            "visible": True,
        },
        {
            "sources": {
                "#set": [],
            },
            "visible": False,
        },
        {
            "sources": {
                "#set": [
                    "project",
                ],
            },
            "visible": True,
        },
        {
            "sources": {
                "#set": [
                    "attributeParent",
                    "project",
                ],
            },
            "visible": True,
        },
        {
            "sources": {
                "#set": [
                    "attributeParent",
                ],
            },
            "visible": False,
        },
        {
            "sources": {
                "#set": [
                    "ancestor",
                    "attributeParent",
                ],
            },
            "visible": True,
        },
        {
            "sources": {
                "#set": [
                    "ancestor",
                    "attributeParent",
                    "unrelated",
                ],
            },
            "visible": True,
        },
        {
            "sources": {
                "#set": [
                    "ancestor",
                    "attributeParent",
                    "directAttribute",
                    "unrelated",
                ],
            },
            "visible": True,
        },
        {
            "sources": {
                "#set": [
                    "attributeParent",
                    "directAttribute",
                    "unrelated",
                ],
            },
            "visible": True,
        },
    ],
    "audit.auditLogTest": [
        {
            "outcome": "allowed",
            "own": True,
            "priorReader": "member",
            "role": "member",
            "view": "personal",
            "within": False,
        },
        {
            "outcome": "allowed",
            "own": False,
            "priorReader": "member",
            "role": "lead",
            "view": "audit",
            "within": True,
        },
        {
            "outcome": "absent",
            "own": False,
            "priorReader": "lead",
            "role": "lead",
            "view": "audit",
            "within": False,
        },
        {
            "outcome": "forbidden",
            "own": False,
            "priorReader": "lead",
            "role": "member",
            "view": "audit",
            "within": True,
        },
        {
            "outcome": "allowed",
            "own": False,
            "priorReader": "member",
            "role": "admin",
            "view": "audit",
            "within": False,
        },
        {
            "outcome": "allowed",
            "own": False,
            "priorReader": "admin",
            "role": "auditor",
            "view": "audit",
            "within": False,
        },
    ],
    "audit.personalLogTest": [
        {
            "outcome": "allowed",
            "own": True,
            "priorReader": "member",
            "role": "member",
            "view": "personal",
            "within": False,
        },
        {
            "outcome": "absent",
            "own": False,
            "priorReader": "member",
            "role": "member",
            "view": "personal",
            "within": True,
        },
        {
            "outcome": "absent",
            "own": False,
            "priorReader": "member",
            "role": "admin",
            "view": "personal",
            "within": True,
        },
        {
            "outcome": "absent",
            "own": False,
            "priorReader": "admin",
            "role": "lead",
            "view": "personal",
            "within": True,
        },
    ],
    "automatic.autoTest": [
        {
            "consent": True,
            "matches": False,
            "outcome": "created",
            "previousApproved": False,
            "route": {
                "tag": "AttributeRule",
                "value": {
                    "#tup": [],
                },
            },
            "status": "pending",
        },
        {
            "consent": True,
            "matches": True,
            "outcome": "created",
            "previousApproved": False,
            "route": {
                "tag": "AttributeRule",
                "value": {
                    "#tup": [],
                },
            },
            "status": "approved",
        },
        {
            "consent": False,
            "matches": True,
            "outcome": "invalid",
            "previousApproved": True,
            "route": {
                "tag": "ConsentRule",
                "value": {
                    "#tup": [],
                },
            },
            "status": "absent",
        },
        {
            "consent": True,
            "matches": False,
            "outcome": "created",
            "previousApproved": False,
            "route": {
                "tag": "ConsentRule",
                "value": {
                    "#tup": [],
                },
            },
            "status": "approved",
        },
        {
            "consent": True,
            "matches": False,
            "outcome": "created",
            "previousApproved": True,
            "route": {
                "tag": "AttributeRule",
                "value": {
                    "#tup": [],
                },
            },
            "status": "pending",
        },
    ],
    "credentials.lifetimeTest": [
        {
            "age": 0,
            "apiMinutes": 60,
            "currentGeneration": True,
            "keyAllows": True,
            "outcome": "allowed",
            "projectMinutes": 60,
            "userAllows": True,
        },
        {
            "age": 59,
            "apiMinutes": 1,
            "currentGeneration": True,
            "keyAllows": True,
            "outcome": "allowed",
            "projectMinutes": 2,
            "userAllows": True,
        },
        {
            "age": 60,
            "apiMinutes": 1,
            "currentGeneration": True,
            "keyAllows": True,
            "outcome": "unauthenticated",
            "projectMinutes": 2,
            "userAllows": True,
        },
        {
            "age": 119,
            "apiMinutes": 60,
            "currentGeneration": True,
            "keyAllows": True,
            "outcome": "allowed",
            "projectMinutes": 2,
            "userAllows": True,
        },
        {
            "age": 120,
            "apiMinutes": 60,
            "currentGeneration": True,
            "keyAllows": True,
            "outcome": "unauthenticated",
            "projectMinutes": 2,
            "userAllows": True,
        },
        {
            "age": 3600,
            "apiMinutes": 60,
            "currentGeneration": True,
            "keyAllows": True,
            "outcome": "unauthenticated",
            "projectMinutes": 60,
            "userAllows": True,
        },
    ],
    "credentials.operationsTest": [
        {
            "age": 0,
            "apiMinutes": 60,
            "currentGeneration": True,
            "keyAllows": True,
            "outcome": "allowed",
            "projectMinutes": 60,
            "userAllows": True,
        },
        {
            "age": 0,
            "apiMinutes": 60,
            "currentGeneration": True,
            "keyAllows": True,
            "outcome": "forbidden",
            "projectMinutes": 60,
            "userAllows": False,
        },
        {
            "age": 0,
            "apiMinutes": 60,
            "currentGeneration": True,
            "keyAllows": False,
            "outcome": "forbidden",
            "projectMinutes": 60,
            "userAllows": True,
        },
        {
            "age": 0,
            "apiMinutes": 60,
            "currentGeneration": True,
            "keyAllows": False,
            "outcome": "forbidden",
            "projectMinutes": 60,
            "userAllows": False,
        },
    ],
    "credentials.rotatedTest": [
        {
            "age": 0,
            "apiMinutes": 60,
            "currentGeneration": True,
            "keyAllows": True,
            "outcome": "allowed",
            "projectMinutes": 60,
            "userAllows": True,
        },
        {
            "age": 0,
            "apiMinutes": 60,
            "currentGeneration": False,
            "keyAllows": True,
            "outcome": "unauthenticated",
            "projectMinutes": 60,
            "userAllows": True,
        },
        {
            "age": 0,
            "apiMinutes": 60,
            "currentGeneration": False,
            "keyAllows": True,
            "outcome": "unauthenticated",
            "projectMinutes": 60,
            "userAllows": True,
        },
    ],
    "definition.saveTest": [
        {
            "accepted": False,
            "example": "",
            "source": "",
            "stored": "",
        },
        {
            "accepted": False,
            "example": "missing",
            "source": "json",
            "stored": "",
        },
        {
            "accepted": True,
            "example": "valid",
            "source": "json",
            "stored": "yaml",
        },
        {
            "accepted": False,
            "example": "invalid",
            "source": "yaml",
            "stored": "yaml",
        },
        {
            "accepted": True,
            "example": "valid",
            "source": "yaml",
            "stored": "yaml",
        },
    ],
    "directory.transferTest": [
        {
            "operation": "init",
            "outcome": "idle",
            "parent": "source",
        },
        {
            "operation": "delete",
            "outcome": "conflict",
            "parent": "source",
        },
        {
            "operation": "child",
            "outcome": "invalid",
            "parent": "source",
        },
        {
            "operation": "self",
            "outcome": "invalid",
            "parent": "source",
        },
        {
            "operation": "otherKind",
            "outcome": "invalid",
            "parent": "source",
        },
        {
            "operation": "transfer",
            "outcome": "allowed",
            "parent": "successor",
        },
        {
            "operation": "transfer",
            "outcome": "allowed",
            "parent": "successor",
        },
    ],
    "email.contactTest": [
        {
            "operation": "init",
            "previouslyUpdated": False,
            "updated": False,
            "verified": False,
        },
        {
            "operation": "preview",
            "previouslyUpdated": False,
            "updated": False,
            "verified": False,
        },
        {
            "operation": "mismatch",
            "previouslyUpdated": False,
            "updated": False,
            "verified": True,
        },
        {
            "operation": "disabled",
            "previouslyUpdated": False,
            "updated": False,
            "verified": True,
        },
        {
            "operation": "retired",
            "previouslyUpdated": False,
            "updated": False,
            "verified": False,
        },
        {
            "operation": "apply",
            "previouslyUpdated": False,
            "updated": True,
            "verified": True,
        },
        {
            "operation": "apply",
            "previouslyUpdated": True,
            "updated": True,
            "verified": False,
        },
    ],
    "entitlement.principalTest": [
        {
            "caller": "holder",
            "gates": {
                "#set": [],
            },
            "permitted": False,
            "scope": "absent",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [],
            },
            "permitted": True,
            "scope": "personal",
        },
        {
            "caller": "colleague",
            "gates": {
                "#set": [],
            },
            "permitted": False,
            "scope": "personal",
        },
        {
            "caller": "shared",
            "gates": {
                "#set": [],
            },
            "permitted": False,
            "scope": "personal",
        },
        {
            "caller": "machine",
            "gates": {
                "#set": [],
            },
            "permitted": False,
            "scope": "personal",
        },
        {
            "caller": "colleague",
            "gates": {
                "#set": [],
            },
            "permitted": True,
            "scope": "project",
        },
        {
            "caller": "machine",
            "gates": {
                "#set": [],
            },
            "permitted": True,
            "scope": "project",
        },
    ],
    "entitlement.stopTest": [
        {
            "caller": "holder",
            "gates": {
                "#set": [],
            },
            "permitted": False,
            "scope": "absent",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [],
            },
            "permitted": True,
            "scope": "project",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [
                    "suspended",
                ],
            },
            "permitted": False,
            "scope": "project",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [
                    "stopped",
                    "suspended",
                ],
            },
            "permitted": False,
            "scope": "project",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [
                    "stopped",
                ],
            },
            "permitted": False,
            "scope": "project",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [
                    "outside",
                    "stopped",
                ],
            },
            "permitted": False,
            "scope": "project",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [
                    "outside",
                    "revokedKey",
                    "stopped",
                ],
            },
            "permitted": False,
            "scope": "project",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [
                    "revokedKey",
                    "stopped",
                ],
            },
            "permitted": False,
            "scope": "project",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [
                    "revokedKey",
                ],
            },
            "permitted": False,
            "scope": "project",
        },
        {
            "caller": "holder",
            "gates": {
                "#set": [],
            },
            "permitted": True,
            "scope": "project",
        },
    ],
    "exchange.exchangeTest": [
        {
            "identity": True,
            "mode": {
                "tag": "App",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "init",
            "original": True,
            "outcome": "idle",
            "rotated": {
                "#set": [],
            },
        },
        {
            "identity": True,
            "mode": {
                "tag": "App",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "exchange",
            "original": True,
            "outcome": "allowed",
            "rotated": {
                "#set": [],
            },
        },
        {
            "identity": False,
            "mode": {
                "tag": "App",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "exchange",
            "original": True,
            "outcome": "unauthenticated",
            "rotated": {
                "#set": [],
            },
        },
        {
            "identity": False,
            "mode": {
                "tag": "App",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "rotate",
            "original": False,
            "outcome": "idle",
            "rotated": {
                "#set": [
                    {
                        "tag": "App",
                        "value": {
                            "#tup": [],
                        },
                    },
                ],
            },
        },
        {
            "identity": True,
            "mode": {
                "tag": "App",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "exchange",
            "original": True,
            "outcome": "unauthenticated",
            "rotated": {
                "#set": [
                    {
                        "tag": "App",
                        "value": {
                            "#tup": [],
                        },
                    },
                ],
            },
        },
        {
            "identity": True,
            "mode": {
                "tag": "App",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "exchange",
            "original": False,
            "outcome": "allowed",
            "rotated": {
                "#set": [
                    {
                        "tag": "App",
                        "value": {
                            "#tup": [],
                        },
                    },
                ],
            },
        },
        {
            "identity": False,
            "mode": {
                "tag": "System",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "exchange",
            "original": True,
            "outcome": "allowed",
            "rotated": {
                "#set": [
                    {
                        "tag": "App",
                        "value": {
                            "#tup": [],
                        },
                    },
                ],
            },
        },
        {
            "identity": True,
            "mode": {
                "tag": "System",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "exchange",
            "original": True,
            "outcome": "invalidIdentity",
            "rotated": {
                "#set": [
                    {
                        "tag": "App",
                        "value": {
                            "#tup": [],
                        },
                    },
                ],
            },
        },
        {
            "identity": False,
            "mode": {
                "tag": "System",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "rotate",
            "original": False,
            "outcome": "idle",
            "rotated": {
                "#set": [
                    {
                        "tag": "App",
                        "value": {
                            "#tup": [],
                        },
                    },
                    {
                        "tag": "System",
                        "value": {
                            "#tup": [],
                        },
                    },
                ],
            },
        },
        {
            "identity": False,
            "mode": {
                "tag": "System",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "exchange",
            "original": True,
            "outcome": "unauthenticated",
            "rotated": {
                "#set": [
                    {
                        "tag": "App",
                        "value": {
                            "#tup": [],
                        },
                    },
                    {
                        "tag": "System",
                        "value": {
                            "#tup": [],
                        },
                    },
                ],
            },
        },
        {
            "identity": False,
            "mode": {
                "tag": "System",
                "value": {
                    "#tup": [],
                },
            },
            "operation": "exchange",
            "original": False,
            "outcome": "allowed",
            "rotated": {
                "#set": [
                    {
                        "tag": "App",
                        "value": {
                            "#tup": [],
                        },
                    },
                    {
                        "tag": "System",
                        "value": {
                            "#tup": [],
                        },
                    },
                ],
            },
        },
    ],
    "grantmanagement.managedTest": [
        {
            "outcome": "forbidden",
            "role": "member",
            "target": "shared",
            "visible": False,
        },
        {
            "outcome": "allowed",
            "role": "provider",
            "target": "outside",
            "visible": True,
        },
        {
            "outcome": "allowed",
            "role": "projectLeader",
            "target": "shared",
            "visible": True,
        },
        {
            "outcome": "allowed",
            "role": "projectLeader",
            "target": "personal",
            "visible": True,
        },
        {
            "outcome": "allowed",
            "role": "projectLeader",
            "target": "private",
            "visible": True,
        },
        {
            "outcome": "forbidden",
            "role": "projectLeader",
            "target": "outside",
            "visible": False,
        },
        {
            "outcome": "allowed",
            "role": "departmentLeader",
            "target": "shared",
            "visible": True,
        },
        {
            "outcome": "allowed",
            "role": "departmentLeader",
            "target": "personal",
            "visible": True,
        },
        {
            "outcome": "allowed",
            "role": "departmentLeader",
            "target": "private",
            "visible": True,
        },
        {
            "outcome": "forbidden",
            "role": "departmentLeader",
            "target": "outside",
            "visible": False,
        },
    ],
    "grants.closedTest": [
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "init",
            "outcome": "idle",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "absent",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "apply",
            "outcome": "created",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "withdraw",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "withdrawn",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": False,
            "operation": "unpublish",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "withdrawn",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": False,
            "operation": "apply",
            "outcome": "conflict",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "withdrawn",
        },
    ],
    "grants.handoffTest": [
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "init",
            "outcome": "idle",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "absent",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "apply",
            "outcome": "created",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "approve",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": True,
            "forwarded": False,
            "listed": True,
            "operation": "revokeBeforeForward",
            "outcome": "forbidden",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "revoked",
        },
    ],
    "grants.lifecycleTest": [
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "init",
            "outcome": "idle",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "absent",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "apply",
            "outcome": "created",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "invoke",
            "outcome": "forbidden",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "approve",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": False,
            "forwarded": True,
            "listed": True,
            "operation": "invoke",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": False,
            "operation": "unpublish",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": False,
            "forwarded": True,
            "listed": False,
            "operation": "invoke",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": True,
            "forwarded": False,
            "listed": False,
            "operation": "revoke",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "revoked",
        },
        {
            "cancelled": True,
            "forwarded": False,
            "listed": False,
            "operation": "invoke",
            "outcome": "forbidden",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "revoked",
        },
    ],
    "grants.reapplyTest": [
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "init",
            "outcome": "idle",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "absent",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "apply",
            "outcome": "created",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "apply",
            "outcome": "conflict",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "reject",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "rejected",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "apply",
            "outcome": "created",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "withdraw",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "withdrawn",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "apply",
            "outcome": "created",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "approve",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "approve",
            "outcome": "conflict",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": True,
            "forwarded": False,
            "listed": True,
            "operation": "revoke",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "revoked",
        },
        {
            "cancelled": True,
            "forwarded": False,
            "listed": True,
            "operation": "apply",
            "outcome": "created",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
    ],
    "grants.scopeTest": [
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "init",
            "outcome": "idle",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "absent",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "apply",
            "outcome": "created",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "pending",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "approve",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": False,
            "forwarded": True,
            "listed": True,
            "operation": "invoke",
            "outcome": "allowed",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "otherEnvironment",
            "outcome": "forbidden",
            "sameEnvironment": False,
            "sameProduct": True,
            "sameProject": True,
            "status": "approved",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "otherProject",
            "outcome": "forbidden",
            "sameEnvironment": True,
            "sameProduct": True,
            "sameProject": False,
            "status": "approved",
        },
        {
            "cancelled": False,
            "forwarded": False,
            "listed": True,
            "operation": "otherProduct",
            "outcome": "forbidden",
            "sameEnvironment": True,
            "sameProduct": False,
            "sameProject": True,
            "status": "approved",
        },
    ],
    "inquiries.confirmationTest": [
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "init",
            "outcome": "idle",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "",
            "submitted": False,
        },
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "submit",
            "outcome": "created",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "",
            "submitted": True,
        },
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "confirm",
            "outcome": "conflict",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "",
            "submitted": True,
        },
        {
            "answer": "確認しました",
            "audits": 1,
            "confirmed": False,
            "operation": "adminReply",
            "outcome": "allowed",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "確認しました",
            "submitted": True,
        },
        {
            "answer": "確認しました",
            "audits": 1,
            "confirmed": False,
            "operation": "otherConfirm",
            "outcome": "forbidden",
            "pendingVersion": 0,
            "previousAnswer": "確認しました",
            "requested": "",
            "submitted": True,
        },
        {
            "answer": "確認しました",
            "audits": 1,
            "confirmed": True,
            "operation": "confirm",
            "outcome": "allowed",
            "pendingVersion": 0,
            "previousAnswer": "確認しました",
            "requested": "",
            "submitted": True,
        },
        {
            "answer": "確認しました",
            "audits": 1,
            "confirmed": True,
            "operation": "confirm",
            "outcome": "allowed",
            "pendingVersion": 0,
            "previousAnswer": "確認しました",
            "requested": "",
            "submitted": True,
        },
    ],
    "inquiries.inquiryTest": [
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "init",
            "outcome": "idle",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "",
            "submitted": False,
        },
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "submit",
            "outcome": "created",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "",
            "submitted": True,
        },
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "submit",
            "outcome": "created",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "",
            "submitted": True,
        },
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "otherReply",
            "outcome": "forbidden",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "第三者の回答",
            "submitted": True,
        },
        {
            "answer": "確認しました",
            "audits": 1,
            "confirmed": False,
            "operation": "adminReply",
            "outcome": "allowed",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "確認しました",
            "submitted": True,
        },
    ],
    "inquiries.retryTest": [
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "init",
            "outcome": "idle",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "",
            "submitted": False,
        },
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "submit",
            "outcome": "created",
            "pendingVersion": 0,
            "previousAnswer": "",
            "requested": "",
            "submitted": True,
        },
        {
            "answer": "",
            "audits": 0,
            "confirmed": False,
            "operation": "beginReply",
            "outcome": "idle",
            "pendingVersion": 1,
            "previousAnswer": "",
            "requested": "別の回答",
            "submitted": True,
        },
        {
            "answer": "確認しました",
            "audits": 1,
            "confirmed": False,
            "operation": "adminReply",
            "outcome": "allowed",
            "pendingVersion": 1,
            "previousAnswer": "",
            "requested": "確認しました",
            "submitted": True,
        },
        {
            "answer": "確認しました",
            "audits": 1,
            "confirmed": False,
            "operation": "finishReply",
            "outcome": "conflict",
            "pendingVersion": 0,
            "previousAnswer": "確認しました",
            "requested": "別の回答",
            "submitted": True,
        },
        {
            "answer": "確認しました",
            "audits": 1,
            "confirmed": False,
            "operation": "adminReply",
            "outcome": "allowed",
            "pendingVersion": 0,
            "previousAnswer": "確認しました",
            "requested": "確認しました",
            "submitted": True,
        },
        {
            "answer": "確認しました",
            "audits": 1,
            "confirmed": False,
            "operation": "adminReply",
            "outcome": "conflict",
            "pendingVersion": 0,
            "previousAnswer": "確認しました",
            "requested": "別の回答",
            "submitted": True,
        },
    ],
    "interest.departmentTest": [
        {
            "allowed": False,
            "leader": False,
            "mode": "off",
        },
        {
            "allowed": True,
            "leader": False,
            "mode": "members",
        },
        {
            "allowed": False,
            "leader": False,
            "mode": "leaders",
        },
        {
            "allowed": True,
            "leader": True,
            "mode": "leaders",
        },
        {
            "allowed": False,
            "leader": True,
            "mode": "off",
        },
    ],
    "invocationaccess.invocationTest": [
        {
            "axes": {
                "#map": [
                    [
                        "approved",
                        1,
                    ],
                    [
                        "audience",
                        8,
                    ],
                    [
                        "member",
                        2,
                    ],
                    [
                        "personal",
                        4,
                    ],
                    [
                        "stopped",
                        16,
                    ],
                ],
            },
            "evaluated": False,
            "methods": {
                "#set": [
                    "DELETE",
                    "GET",
                    "PATCH",
                    "POST",
                    "PUT",
                ],
            },
            "permitted": {
                "#set": [],
            },
        },
        {
            "axes": {
                "#map": [
                    [
                        "approved",
                        1,
                    ],
                    [
                        "audience",
                        8,
                    ],
                    [
                        "member",
                        2,
                    ],
                    [
                        "personal",
                        4,
                    ],
                    [
                        "stopped",
                        16,
                    ],
                ],
            },
            "evaluated": True,
            "methods": {
                "#set": [
                    "DELETE",
                    "GET",
                    "PATCH",
                    "POST",
                    "PUT",
                ],
            },
            "permitted": {
                "#set": [
                    11,
                    13,
                    15,
                ],
            },
        },
    ],
    "membership.membershipTest": [
        {
            "leader": False,
            "member": False,
            "operation": "init",
        },
        {
            "leader": False,
            "member": True,
            "operation": "join",
        },
        {
            "leader": True,
            "member": True,
            "operation": "lead",
        },
        {
            "leader": False,
            "member": True,
            "operation": "join",
        },
        {
            "leader": False,
            "member": False,
            "operation": "leave",
        },
    ],
    "metadataview.supervisorTest": [
        {
            "groupLed": False,
            "memberLinked": False,
            "ruleActive": False,
            "visible": False,
        },
        {
            "groupLed": True,
            "memberLinked": True,
            "ruleActive": False,
            "visible": False,
        },
        {
            "groupLed": True,
            "memberLinked": True,
            "ruleActive": True,
            "visible": True,
        },
        {
            "groupLed": True,
            "memberLinked": False,
            "ruleActive": True,
            "visible": False,
        },
        {
            "groupLed": False,
            "memberLinked": True,
            "ruleActive": True,
            "visible": False,
        },
    ],
    "notifications.readTest": [
        {
            "operation": "init",
            "seen": {
                "#set": [],
            },
            "sent": False,
        },
        {
            "operation": "send",
            "seen": {
                "#set": [],
            },
            "sent": True,
        },
        {
            "operation": "consumer",
            "seen": {
                "#set": [
                    "consumer",
                ],
            },
            "sent": True,
        },
        {
            "operation": "consumer",
            "seen": {
                "#set": [
                    "consumer",
                ],
            },
            "sent": True,
        },
        {
            "operation": "provider",
            "seen": {
                "#set": [
                    "consumer",
                    "provider",
                ],
            },
            "sent": True,
        },
    ],
    "portalaccess.adminTest": [
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "",
            "permitted": {
                "#set": [],
            },
            "screens": {
                "#set": [],
            },
        },
        {
            "apis": {
                "#set": [
                    "DELETE /api/members/{subject}",
                    "DELETE /api/workspace/memberships",
                    "DELETE /api/workspace/units/{key}",
                    "GET /api/members",
                    "GET /api/members/{subject}/profile",
                    "GET /api/workspace/unit-summaries",
                    "GET /api/workspace/units/{key}/lifecycle-preview",
                    "PATCH /api/members/{subject}/profile",
                    "POST /api/members",
                    "POST /api/workspace/units/{key}/transfer",
                    "PUT /api/apis/{key}/suspension",
                    "PUT /api/inquiries/{inquiry_id}/reply",
                    "PUT /api/members/{subject}/admin-role",
                    "PUT /api/publication-policy",
                    "PUT /api/workspace/memberships",
                    "PUT /api/workspace/metadata/{key}",
                    "PUT /api/workspace/product-tags",
                    "PUT /api/workspace/units/{key}",
                ],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "admin",
            "permitted": {
                "#set": [
                    1,
                    101,
                    103,
                    105,
                    107,
                    109,
                    11,
                    111,
                    113,
                    115,
                    117,
                    119,
                    121,
                    123,
                    125,
                    127,
                    13,
                    15,
                    17,
                    19,
                    21,
                    23,
                    25,
                    27,
                    29,
                    3,
                    31,
                    33,
                    35,
                    37,
                    39,
                    41,
                    43,
                    45,
                    47,
                    49,
                    5,
                    51,
                    53,
                    55,
                    57,
                    59,
                    61,
                    63,
                    65,
                    67,
                    69,
                    7,
                    71,
                    73,
                    75,
                    77,
                    79,
                    81,
                    83,
                    85,
                    87,
                    89,
                    9,
                    91,
                    93,
                    95,
                    97,
                    99,
                ],
            },
            "screens": {
                "#set": [
                    "departments/create",
                    "member-profile/",
                    "members",
                    "members/create",
                    "members/manage/",
                    "metadata/",
                    "projects/create",
                ],
            },
        },
    ],
    "portalaccess.assetOwnerTest": [
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "",
            "permitted": {
                "#set": [],
            },
            "screens": {
                "#set": [],
            },
        },
        {
            "apis": {
                "#set": [
                    "DELETE /api/apis/{key}",
                    "GET /api/apis/{key}/operation-policy",
                    "GET /api/apis/{key}/policy",
                    "GET /api/apis/{key}/traffic-limits",
                    "POST /api/apis/{key}/change-preview",
                    "PUT /api/apis/{key}",
                    "PUT /api/apis/{key}/operation-policy",
                    "PUT /api/apis/{key}/policy",
                    "PUT /api/apis/{key}/publication",
                    "PUT /api/apis/{key}/traffic-limits/{environment}",
                    "PUT /api/apis/{key}/version-retirement/{environment}",
                ],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "asset_owner",
            "permitted": {
                "#set": [
                    10,
                    104,
                    105,
                    106,
                    107,
                    108,
                    109,
                    11,
                    110,
                    111,
                    12,
                    120,
                    121,
                    122,
                    123,
                    124,
                    125,
                    126,
                    127,
                    13,
                    14,
                    15,
                    24,
                    25,
                    26,
                    27,
                    28,
                    29,
                    30,
                    31,
                    40,
                    41,
                    42,
                    43,
                    44,
                    45,
                    46,
                    47,
                    56,
                    57,
                    58,
                    59,
                    60,
                    61,
                    62,
                    63,
                    72,
                    73,
                    74,
                    75,
                    76,
                    77,
                    78,
                    79,
                    8,
                    88,
                    89,
                    9,
                    90,
                    91,
                    92,
                    93,
                    94,
                    95,
                ],
            },
            "screens": {
                "#set": [],
            },
        },
    ],
    "portalaccess.auditTest": [
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "",
            "permitted": {
                "#set": [],
            },
            "screens": {
                "#set": [],
            },
        },
        {
            "apis": {
                "#set": [
                    "GET /api/audit/stop-reason",
                ],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "audit",
            "permitted": {
                "#set": [
                    1,
                    10,
                    100,
                    101,
                    102,
                    103,
                    105,
                    106,
                    107,
                    108,
                    109,
                    11,
                    110,
                    111,
                    113,
                    114,
                    115,
                    116,
                    117,
                    118,
                    119,
                    12,
                    121,
                    122,
                    123,
                    124,
                    125,
                    126,
                    127,
                    13,
                    14,
                    15,
                    17,
                    18,
                    19,
                    2,
                    20,
                    21,
                    22,
                    23,
                    25,
                    26,
                    27,
                    28,
                    29,
                    3,
                    30,
                    31,
                    33,
                    34,
                    35,
                    36,
                    37,
                    38,
                    39,
                    4,
                    41,
                    42,
                    43,
                    44,
                    45,
                    46,
                    47,
                    49,
                    5,
                    50,
                    51,
                    52,
                    53,
                    54,
                    55,
                    57,
                    58,
                    59,
                    6,
                    60,
                    61,
                    62,
                    63,
                    65,
                    66,
                    67,
                    68,
                    69,
                    7,
                    70,
                    71,
                    73,
                    74,
                    75,
                    76,
                    77,
                    78,
                    79,
                    81,
                    82,
                    83,
                    84,
                    85,
                    86,
                    87,
                    89,
                    9,
                    90,
                    91,
                    92,
                    93,
                    94,
                    95,
                    97,
                    98,
                    99,
                ],
            },
            "screens": {
                "#set": [
                    "audit-logs",
                    "audit-logs/",
                ],
            },
        },
    ],
    "portalaccess.interestTest": [
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "",
            "permitted": {
                "#set": [],
            },
            "screens": {
                "#set": [],
            },
        },
        {
            "apis": {
                "#set": [
                    "GET /api/catalog-interest",
                ],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "interest",
            "permitted": {
                "#set": [
                    1,
                    100,
                    101,
                    102,
                    103,
                    104,
                    105,
                    106,
                    107,
                    108,
                    109,
                    11,
                    110,
                    111,
                    112,
                    113,
                    114,
                    115,
                    116,
                    117,
                    118,
                    119,
                    120,
                    121,
                    122,
                    123,
                    124,
                    125,
                    126,
                    127,
                    13,
                    15,
                    17,
                    19,
                    21,
                    23,
                    25,
                    27,
                    29,
                    3,
                    31,
                    32,
                    33,
                    34,
                    35,
                    36,
                    37,
                    38,
                    39,
                    40,
                    41,
                    42,
                    43,
                    44,
                    45,
                    46,
                    47,
                    48,
                    49,
                    5,
                    50,
                    51,
                    52,
                    53,
                    54,
                    55,
                    56,
                    57,
                    58,
                    59,
                    60,
                    61,
                    62,
                    63,
                    65,
                    67,
                    69,
                    7,
                    71,
                    73,
                    75,
                    77,
                    79,
                    81,
                    83,
                    85,
                    87,
                    89,
                    9,
                    91,
                    93,
                    95,
                    96,
                    97,
                    98,
                    99,
                ],
            },
            "screens": {
                "#set": [
                    "catalog-interest",
                ],
            },
        },
    ],
    "portalaccess.manageGrantsTest": [
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "",
            "permitted": {
                "#set": [],
            },
            "screens": {
                "#set": [],
            },
        },
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "manage_grants",
            "permitted": {
                "#set": [
                    10,
                    100,
                    101,
                    102,
                    103,
                    104,
                    105,
                    106,
                    107,
                    108,
                    109,
                    11,
                    110,
                    111,
                    112,
                    113,
                    114,
                    115,
                    116,
                    117,
                    118,
                    119,
                    12,
                    120,
                    121,
                    122,
                    123,
                    124,
                    125,
                    126,
                    127,
                    13,
                    14,
                    15,
                    16,
                    17,
                    18,
                    19,
                    20,
                    21,
                    22,
                    23,
                    24,
                    25,
                    26,
                    27,
                    28,
                    29,
                    30,
                    31,
                    36,
                    37,
                    38,
                    39,
                    4,
                    40,
                    41,
                    42,
                    43,
                    44,
                    45,
                    46,
                    47,
                    48,
                    49,
                    5,
                    50,
                    51,
                    52,
                    53,
                    54,
                    55,
                    56,
                    57,
                    58,
                    59,
                    6,
                    60,
                    61,
                    62,
                    63,
                    68,
                    69,
                    7,
                    70,
                    71,
                    72,
                    73,
                    74,
                    75,
                    76,
                    77,
                    78,
                    79,
                    8,
                    80,
                    81,
                    82,
                    83,
                    84,
                    85,
                    86,
                    87,
                    88,
                    89,
                    9,
                    90,
                    91,
                    92,
                    93,
                    94,
                    95,
                ],
            },
            "screens": {
                "#set": [
                    "managed-grants",
                ],
            },
        },
    ],
    "portalaccess.memberTest": [
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "",
            "permitted": {
                "#set": [],
            },
            "screens": {
                "#set": [],
            },
        },
        {
            "apis": {
                "#set": [
                    "DELETE /api/keys/{key}",
                    "GET /api/access-logs",
                    "GET /api/access-logs/detail",
                    "GET /api/access-logs/dimensions",
                    "GET /api/access-logs/download",
                    "GET /api/alerts",
                    "GET /api/apis",
                    "GET /api/apis/{key}",
                    "GET /api/audit",
                    "GET /api/catalog-page",
                    "GET /api/chat",
                    "GET /api/credential-limits/{kind}/{key}",
                    "GET /api/credentials/options",
                    "GET /api/dashboard",
                    "GET /api/dashboard/active-entitlements",
                    "GET /api/inquiries",
                    "GET /api/inquiry-board",
                    "GET /api/key-assets",
                    "GET /api/keys",
                    "GET /api/managed-grants",
                    "GET /api/management-targets",
                    "GET /api/me",
                    "GET /api/me/profile",
                    "GET /api/metric-dimensions",
                    "GET /api/metrics",
                    "GET /api/metrics/monthly",
                    "GET /api/notifications",
                    "GET /api/notifications/count",
                    "GET /api/publication-policy",
                    "GET /api/publication-requests",
                    "GET /api/requests",
                    "GET /api/task-assignment",
                    "GET /api/task-reviews",
                    "GET /api/tasks/{task_key}",
                    "GET /api/workspace",
                    "GET /api/workspace/units/{key}/usage",
                    "PATCH /api/me/profile",
                    "POST /api/apis/{key}/publication-decisions",
                    "POST /api/apis/{key}/requests",
                    "POST /api/chat",
                    "POST /api/credentials",
                    "POST /api/credentials/{key_id}/rotate",
                    "POST /api/credentials/{key_id}/token",
                    "POST /api/inquiries",
                    "POST /api/keys",
                    "POST /api/notifications",
                    "POST /api/requests/{key}/{project}/{environment}",
                    "POST /api/requests/{key}/{project}/{environment}/{principal}",
                    "PUT /api/alerts",
                    "PUT /api/credential-limits/{kind}/{key}",
                    "PUT /api/inquiries/{inquiry_id}/confirmation",
                    "PUT /api/notifications/{key}/read",
                    "PUT /api/task-assignment",
                    "PUT /api/workspace/units/{key}/state",
                ],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "member",
            "permitted": {
                "#set": [
                    0,
                    1,
                    10,
                    100,
                    101,
                    102,
                    103,
                    104,
                    105,
                    106,
                    107,
                    108,
                    109,
                    11,
                    110,
                    111,
                    112,
                    113,
                    114,
                    115,
                    116,
                    117,
                    118,
                    119,
                    12,
                    120,
                    121,
                    122,
                    123,
                    124,
                    125,
                    126,
                    127,
                    13,
                    14,
                    15,
                    16,
                    17,
                    18,
                    19,
                    2,
                    20,
                    21,
                    22,
                    23,
                    24,
                    25,
                    26,
                    27,
                    28,
                    29,
                    3,
                    30,
                    31,
                    32,
                    33,
                    34,
                    35,
                    36,
                    37,
                    38,
                    39,
                    4,
                    40,
                    41,
                    42,
                    43,
                    44,
                    45,
                    46,
                    47,
                    48,
                    49,
                    5,
                    50,
                    51,
                    52,
                    53,
                    54,
                    55,
                    56,
                    57,
                    58,
                    59,
                    6,
                    60,
                    61,
                    62,
                    63,
                    64,
                    65,
                    66,
                    67,
                    68,
                    69,
                    7,
                    70,
                    71,
                    72,
                    73,
                    74,
                    75,
                    76,
                    77,
                    78,
                    79,
                    8,
                    80,
                    81,
                    82,
                    83,
                    84,
                    85,
                    86,
                    87,
                    88,
                    89,
                    9,
                    90,
                    91,
                    92,
                    93,
                    94,
                    95,
                    96,
                    97,
                    98,
                    99,
                ],
            },
            "screens": {
                "#set": [
                    "alerts",
                    "alerts/create",
                    "api/",
                    "apply/",
                    "attributes/",
                    "audit",
                    "catalog",
                    "chat",
                    "console",
                    "console-history",
                    "console/",
                    "dashboard",
                    "departments",
                    "departments/",
                    "departments/edit/",
                    "departments/member/",
                    "departments/monitor/",
                    "guide",
                    "guide/",
                    "home",
                    "inbox",
                    "inquiries",
                    "inquiries/create",
                    "keys",
                    "keys/create",
                    "logs",
                    "logs/",
                    "metadata",
                    "metrics",
                    "mine",
                    "notifications",
                    "notifications/create",
                    "profile",
                    "projects",
                    "projects/",
                    "projects/edit/",
                    "projects/member/",
                    "projects/monitor/",
                    "tasks",
                    "tasks/",
                    "workspace",
                ],
            },
        },
    ],
    "portalaccess.providerTest": [
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "",
            "permitted": {
                "#set": [],
            },
            "screens": {
                "#set": [],
            },
        },
        {
            "apis": {
                "#set": [
                    "POST /api/definition-preview",
                    "POST /api/tag-preview",
                ],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "provider",
            "permitted": {
                "#set": [
                    10,
                    104,
                    105,
                    106,
                    107,
                    108,
                    109,
                    11,
                    110,
                    111,
                    112,
                    113,
                    114,
                    115,
                    116,
                    117,
                    118,
                    119,
                    12,
                    120,
                    121,
                    122,
                    123,
                    124,
                    125,
                    126,
                    127,
                    13,
                    14,
                    15,
                    16,
                    17,
                    18,
                    19,
                    20,
                    21,
                    22,
                    23,
                    24,
                    25,
                    26,
                    27,
                    28,
                    29,
                    30,
                    31,
                    40,
                    41,
                    42,
                    43,
                    44,
                    45,
                    46,
                    47,
                    48,
                    49,
                    50,
                    51,
                    52,
                    53,
                    54,
                    55,
                    56,
                    57,
                    58,
                    59,
                    60,
                    61,
                    62,
                    63,
                    72,
                    73,
                    74,
                    75,
                    76,
                    77,
                    78,
                    79,
                    8,
                    80,
                    81,
                    82,
                    83,
                    84,
                    85,
                    86,
                    87,
                    88,
                    89,
                    9,
                    90,
                    91,
                    92,
                    93,
                    94,
                    95,
                ],
            },
            "screens": {
                "#set": [
                    "edit/",
                    "inventory",
                    "register",
                    "version-retirement/",
                ],
            },
        },
    ],
    "portalaccess.registerTest": [
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "",
            "permitted": {
                "#set": [],
            },
            "screens": {
                "#set": [],
            },
        },
        {
            "apis": {
                "#set": [
                    "POST /api/apis",
                ],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "register",
            "permitted": {
                "#set": [
                    10,
                    104,
                    105,
                    106,
                    107,
                    108,
                    109,
                    11,
                    110,
                    111,
                    12,
                    120,
                    121,
                    122,
                    123,
                    124,
                    125,
                    126,
                    127,
                    13,
                    14,
                    15,
                    24,
                    25,
                    26,
                    27,
                    28,
                    29,
                    30,
                    31,
                    40,
                    41,
                    42,
                    43,
                    44,
                    45,
                    46,
                    47,
                    56,
                    57,
                    58,
                    59,
                    60,
                    61,
                    62,
                    63,
                    72,
                    73,
                    74,
                    75,
                    76,
                    77,
                    78,
                    79,
                    8,
                    88,
                    89,
                    9,
                    90,
                    91,
                    92,
                    93,
                    94,
                    95,
                ],
            },
            "screens": {
                "#set": [],
            },
        },
    ],
    "portalaccess.reviewTrialTest": [
        {
            "apis": {
                "#set": [],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "",
            "permitted": {
                "#set": [],
            },
            "screens": {
                "#set": [],
            },
        },
        {
            "apis": {
                "#set": [
                    "POST /api/review-flow-trial",
                ],
            },
            "axes": {
                "#map": [
                    [
                        "admin",
                        1,
                    ],
                    [
                        "auditor",
                        2,
                    ],
                    [
                        "leader",
                        4,
                    ],
                    [
                        "otherOwner",
                        16,
                    ],
                    [
                        "publication",
                        64,
                    ],
                    [
                        "scope",
                        32,
                    ],
                    [
                        "targetOwner",
                        8,
                    ],
                ],
            },
            "operation": "review_trial",
            "permitted": {
                "#set": [
                    10,
                    101,
                    103,
                    105,
                    107,
                    109,
                    11,
                    111,
                    113,
                    115,
                    117,
                    119,
                    12,
                    121,
                    123,
                    125,
                    127,
                    13,
                    14,
                    15,
                    24,
                    25,
                    26,
                    27,
                    28,
                    29,
                    30,
                    31,
                    40,
                    41,
                    42,
                    43,
                    44,
                    45,
                    46,
                    47,
                    56,
                    57,
                    58,
                    59,
                    60,
                    61,
                    62,
                    63,
                    65,
                    67,
                    69,
                    71,
                    73,
                    75,
                    77,
                    79,
                    8,
                    81,
                    83,
                    85,
                    87,
                    89,
                    9,
                    91,
                    93,
                    95,
                    97,
                    99,
                ],
            },
            "screens": {
                "#set": [],
            },
        },
    ],
    "products.deleteTest": [
        {
            "accessStatus": "absent",
            "catalogListed": False,
            "pendingReview": False,
            "productOperation": "init",
            "removed": False,
        },
        {
            "accessStatus": "absent",
            "catalogListed": False,
            "pendingReview": True,
            "productOperation": "submitPublication",
            "removed": False,
        },
        {
            "accessStatus": "absent",
            "catalogListed": True,
            "pendingReview": False,
            "productOperation": "publish",
            "removed": False,
        },
        {
            "accessStatus": "pending",
            "catalogListed": True,
            "pendingReview": False,
            "productOperation": "apply",
            "removed": False,
        },
        {
            "accessStatus": "approved",
            "catalogListed": True,
            "pendingReview": False,
            "productOperation": "approve",
            "removed": False,
        },
        {
            "accessStatus": "revoked",
            "catalogListed": False,
            "pendingReview": False,
            "productOperation": "delete",
            "removed": True,
        },
    ],
    "products.editTest": [
        {
            "accessStatus": "absent",
            "catalogListed": False,
            "pendingReview": False,
            "productOperation": "init",
            "removed": False,
        },
        {
            "accessStatus": "absent",
            "catalogListed": False,
            "pendingReview": True,
            "productOperation": "submitPublication",
            "removed": False,
        },
        {
            "accessStatus": "absent",
            "catalogListed": False,
            "pendingReview": False,
            "productOperation": "rename",
            "removed": False,
        },
        {
            "accessStatus": "absent",
            "catalogListed": False,
            "pendingReview": True,
            "productOperation": "submitPublication",
            "removed": False,
        },
        {
            "accessStatus": "absent",
            "catalogListed": True,
            "pendingReview": False,
            "productOperation": "publish",
            "removed": False,
        },
        {
            "accessStatus": "pending",
            "catalogListed": True,
            "pendingReview": False,
            "productOperation": "apply",
            "removed": False,
        },
        {
            "accessStatus": "approved",
            "catalogListed": True,
            "pendingReview": False,
            "productOperation": "approve",
            "removed": False,
        },
        {
            "accessStatus": "approved",
            "catalogListed": True,
            "pendingReview": False,
            "productOperation": "rename",
            "removed": False,
        },
        {
            "accessStatus": "revoked",
            "catalogListed": False,
            "pendingReview": False,
            "productOperation": "structure",
            "removed": False,
        },
    ],
    "products.pendingEditTest": [
        {
            "accessStatus": "absent",
            "catalogListed": False,
            "pendingReview": False,
            "productOperation": "init",
            "removed": False,
        },
        {
            "accessStatus": "absent",
            "catalogListed": False,
            "pendingReview": True,
            "productOperation": "submitPublication",
            "removed": False,
        },
        {
            "accessStatus": "absent",
            "catalogListed": True,
            "pendingReview": False,
            "productOperation": "publish",
            "removed": False,
        },
        {
            "accessStatus": "pending",
            "catalogListed": True,
            "pendingReview": False,
            "productOperation": "apply",
            "removed": False,
        },
        {
            "accessStatus": "rejected",
            "catalogListed": False,
            "pendingReview": False,
            "productOperation": "structure",
            "removed": False,
        },
    ],
    "producttags.classifyTest": [
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [],
            },
            "manual": False,
            "op": "init",
            "phase": "draft",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [],
            },
            "manual": False,
            "op": "submit",
            "phase": "pending",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "manual": False,
            "op": "approve",
            "phase": "live",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "manual": False,
            "op": "configure",
            "phase": "live",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "manual": False,
            "op": "withdraw",
            "phase": "draft",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "manual": False,
            "op": "submit",
            "phase": "pending",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "荷物",
                ],
            },
            "manual": False,
            "op": "approve",
            "phase": "live",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "荷物",
                ],
            },
            "manual": False,
            "op": "withdraw",
            "phase": "draft",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "手動",
                ],
            },
            "manual": True,
            "op": "edit",
            "phase": "draft",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "手動",
                ],
            },
            "manual": True,
            "op": "submit",
            "phase": "pending",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "手動",
                ],
            },
            "manual": True,
            "op": "approve",
            "phase": "live",
        },
    ],
    "producttags.previewTest": [
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [],
            },
            "manual": False,
            "op": "init",
            "phase": "draft",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [],
            },
            "manual": False,
            "op": "preview",
            "phase": "draft",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [],
            },
            "manual": False,
            "op": "submit",
            "phase": "pending",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "manual": False,
            "op": "approve",
            "phase": "live",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "manual": False,
            "op": "configure",
            "phase": "live",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "荷物",
                ],
            },
            "labels": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "manual": False,
            "op": "preview",
            "phase": "live",
        },
    ],
    "producttags.restrictTest": [
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [],
            },
            "manual": False,
            "op": "init",
            "phase": "draft",
        },
        {
            "allowCustom": True,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [
                    "手動",
                ],
            },
            "manual": True,
            "op": "edit",
            "phase": "draft",
        },
        {
            "allowCustom": False,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [
                    "手動",
                ],
            },
            "manual": True,
            "op": "restrict",
            "phase": "draft",
        },
        {
            "allowCustom": False,
            "dictionary": {
                "#set": [
                    "在庫",
                    "配送",
                ],
            },
            "labels": {
                "#set": [
                    "手動",
                ],
            },
            "manual": True,
            "op": "refuse",
            "phase": "draft",
        },
    ],
    "profiles.profileTest": [
        {
            "hasFullName": False,
            "named": False,
            "operation": "init",
            "outcome": "idle",
        },
        {
            "hasFullName": True,
            "named": True,
            "operation": "selfSet",
            "outcome": "allowed",
        },
        {
            "hasFullName": True,
            "named": True,
            "operation": "other",
            "outcome": "forbidden",
        },
        {
            "hasFullName": True,
            "named": True,
            "operation": "stale",
            "outcome": "conflict",
        },
        {
            "hasFullName": True,
            "named": False,
            "operation": "adminClear",
            "outcome": "allowed",
        },
    ],
    "profiles.requiredFullNameTest": [
        {
            "hasFullName": False,
            "named": False,
            "operation": "init",
            "outcome": "idle",
        },
        {
            "hasFullName": False,
            "named": False,
            "operation": "adminClear",
            "outcome": "invalid",
        },
        {
            "hasFullName": True,
            "named": True,
            "operation": "selfSet",
            "outcome": "allowed",
        },
        {
            "hasFullName": True,
            "named": True,
            "operation": "clearFull",
            "outcome": "invalid",
        },
    ],
    "publication.orderedTest": [
        {
            "caller": {
                "tag": "Nobody",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": False,
            "outcome": "idle",
            "releases": 0,
            "stage": 0,
        },
        {
            "caller": {
                "tag": "Administrator",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": False,
            "outcome": "forbidden",
            "releases": 0,
            "stage": 0,
        },
        {
            "caller": {
                "tag": "Applicant",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": False,
            "outcome": "forbidden",
            "releases": 0,
            "stage": 0,
        },
        {
            "caller": {
                "tag": "ProjectLeader",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": False,
            "outcome": "allowed",
            "releases": 0,
            "stage": 1,
        },
        {
            "caller": {
                "tag": "ProjectLeader",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": False,
            "outcome": "forbidden",
            "releases": 0,
            "stage": 1,
        },
        {
            "caller": {
                "tag": "Administrator",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": True,
            "outcome": "allowed",
            "releases": 1,
            "stage": 2,
        },
        {
            "caller": {
                "tag": "Administrator",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": True,
            "outcome": "conflict",
            "releases": 1,
            "stage": 2,
        },
    ],
    "publication.retryTest": [
        {
            "caller": {
                "tag": "Nobody",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": False,
            "outcome": "idle",
            "releases": 0,
            "stage": 0,
        },
        {
            "caller": {
                "tag": "ProjectLeader",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": False,
            "outcome": "allowed",
            "releases": 0,
            "stage": 1,
        },
        {
            "caller": {
                "tag": "Administrator",
                "value": {
                    "#tup": [],
                },
            },
            "connected": False,
            "listed": False,
            "outcome": "unreachable",
            "releases": 0,
            "stage": 1,
        },
        {
            "caller": {
                "tag": "Administrator",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": True,
            "outcome": "allowed",
            "releases": 1,
            "stage": 2,
        },
        {
            "caller": {
                "tag": "Administrator",
                "value": {
                    "#tup": [],
                },
            },
            "connected": True,
            "listed": True,
            "outcome": "conflict",
            "releases": 1,
            "stage": 2,
        },
    ],
    "publicationchanges.restartTest": [
        {
            "operation": "init",
            "outcome": "idle",
            "pending": False,
        },
        {
            "operation": "submit",
            "outcome": "allowed",
            "pending": True,
        },
        {
            "operation": "reject",
            "outcome": "allowed",
            "pending": False,
        },
        {
            "operation": "submit",
            "outcome": "allowed",
            "pending": True,
        },
        {
            "operation": "stale",
            "outcome": "conflict",
            "pending": True,
        },
        {
            "operation": "edit",
            "outcome": "allowed",
            "pending": False,
        },
        {
            "operation": "stale",
            "outcome": "conflict",
            "pending": False,
        },
        {
            "operation": "submit",
            "outcome": "allowed",
            "pending": True,
        },
        {
            "operation": "withdraw",
            "outcome": "allowed",
            "pending": False,
        },
        {
            "operation": "stale",
            "outcome": "conflict",
            "pending": False,
        },
    ],
    "publictargets.destinationTest": [
        {
            "forwarded": False,
            "operation": "init",
            "outcome": "idle",
            "phase": "empty",
            "publicAddress": False,
        },
        {
            "forwarded": False,
            "operation": "invalidUrl",
            "outcome": "invalid",
            "phase": "empty",
            "publicAddress": False,
        },
        {
            "forwarded": False,
            "operation": "register",
            "outcome": "created",
            "phase": "draft",
            "publicAddress": False,
        },
        {
            "forwarded": False,
            "operation": "publish",
            "outcome": "allowed",
            "phase": "published",
            "publicAddress": True,
        },
        {
            "forwarded": True,
            "operation": "invoke",
            "outcome": "allowed",
            "phase": "published",
            "publicAddress": True,
        },
        {
            "forwarded": False,
            "operation": "invoke",
            "outcome": "unreachable",
            "phase": "published",
            "publicAddress": False,
        },
    ],
    "quota.notifyTest": [
        {
            "admitted": 0,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 0,
            "notified": 0,
            "operation": "init",
            "outcome": "idle",
            "stop": True,
            "waiting": {
                "#set": [],
            },
            "worker": "",
        },
        {
            "admitted": 0,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 0,
            "notified": 0,
            "operation": "configure",
            "outcome": "idle",
            "stop": False,
            "waiting": {
                "#set": [],
            },
            "worker": "",
        },
        {
            "admitted": 0,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 0,
            "notified": 0,
            "operation": "start",
            "outcome": "idle",
            "stop": False,
            "waiting": {
                "#set": [
                    "a",
                ],
            },
            "worker": "a",
        },
        {
            "admitted": 1,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 1,
            "notified": 0,
            "operation": "invoke",
            "outcome": "allowed",
            "stop": False,
            "waiting": {
                "#set": [],
            },
            "worker": "a",
        },
        {
            "admitted": 1,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 1,
            "notified": 0,
            "operation": "start",
            "outcome": "idle",
            "stop": False,
            "waiting": {
                "#set": [
                    "a",
                ],
            },
            "worker": "a",
        },
        {
            "admitted": 1,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 1,
            "notified": 0,
            "operation": "start",
            "outcome": "idle",
            "stop": False,
            "waiting": {
                "#set": [
                    "a",
                    "b",
                ],
            },
            "worker": "b",
        },
        {
            "admitted": 2,
            "alerted": True,
            "beforeWindow": 0,
            "calls": 2,
            "notified": 1,
            "operation": "invoke",
            "outcome": "allowed",
            "stop": False,
            "waiting": {
                "#set": [
                    "b",
                ],
            },
            "worker": "a",
        },
        {
            "admitted": 3,
            "alerted": True,
            "beforeWindow": 0,
            "calls": 3,
            "notified": 1,
            "operation": "invoke",
            "outcome": "allowed",
            "stop": False,
            "waiting": {
                "#set": [],
            },
            "worker": "b",
        },
        {
            "admitted": 0,
            "alerted": False,
            "beforeWindow": 1,
            "calls": 0,
            "notified": 1,
            "operation": "configure",
            "outcome": "idle",
            "stop": True,
            "waiting": {
                "#set": [],
            },
            "worker": "",
        },
        {
            "admitted": 0,
            "alerted": False,
            "beforeWindow": 1,
            "calls": 0,
            "notified": 1,
            "operation": "start",
            "outcome": "idle",
            "stop": True,
            "waiting": {
                "#set": [
                    "a",
                ],
            },
            "worker": "a",
        },
        {
            "admitted": 1,
            "alerted": False,
            "beforeWindow": 1,
            "calls": 1,
            "notified": 1,
            "operation": "invoke",
            "outcome": "allowed",
            "stop": True,
            "waiting": {
                "#set": [],
            },
            "worker": "a",
        },
    ],
    "quota.thresholdTest": [
        {
            "admitted": 0,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 0,
            "notified": 0,
            "operation": "init",
            "outcome": "idle",
            "stop": True,
            "waiting": {
                "#set": [],
            },
            "worker": "",
        },
        {
            "admitted": 0,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 0,
            "notified": 0,
            "operation": "start",
            "outcome": "idle",
            "stop": True,
            "waiting": {
                "#set": [
                    "a",
                ],
            },
            "worker": "a",
        },
        {
            "admitted": 1,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 1,
            "notified": 0,
            "operation": "invoke",
            "outcome": "allowed",
            "stop": True,
            "waiting": {
                "#set": [],
            },
            "worker": "a",
        },
        {
            "admitted": 1,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 1,
            "notified": 0,
            "operation": "start",
            "outcome": "idle",
            "stop": True,
            "waiting": {
                "#set": [
                    "a",
                ],
            },
            "worker": "a",
        },
        {
            "admitted": 1,
            "alerted": False,
            "beforeWindow": 0,
            "calls": 1,
            "notified": 0,
            "operation": "start",
            "outcome": "idle",
            "stop": True,
            "waiting": {
                "#set": [
                    "a",
                    "b",
                ],
            },
            "worker": "b",
        },
        {
            "admitted": 2,
            "alerted": True,
            "beforeWindow": 0,
            "calls": 2,
            "notified": 1,
            "operation": "invoke",
            "outcome": "allowed",
            "stop": True,
            "waiting": {
                "#set": [
                    "a",
                ],
            },
            "worker": "b",
        },
        {
            "admitted": 2,
            "alerted": True,
            "beforeWindow": 0,
            "calls": 2,
            "notified": 1,
            "operation": "invoke",
            "outcome": "limited",
            "stop": True,
            "waiting": {
                "#set": [],
            },
            "worker": "a",
        },
        {
            "admitted": 0,
            "alerted": False,
            "beforeWindow": 1,
            "calls": 0,
            "notified": 1,
            "operation": "nextWindow",
            "outcome": "idle",
            "stop": True,
            "waiting": {
                "#set": [],
            },
            "worker": "",
        },
        {
            "admitted": 0,
            "alerted": False,
            "beforeWindow": 1,
            "calls": 0,
            "notified": 1,
            "operation": "start",
            "outcome": "idle",
            "stop": True,
            "waiting": {
                "#set": [
                    "a",
                ],
            },
            "worker": "a",
        },
        {
            "admitted": 1,
            "alerted": False,
            "beforeWindow": 1,
            "calls": 1,
            "notified": 1,
            "operation": "invoke",
            "outcome": "allowed",
            "stop": True,
            "waiting": {
                "#set": [],
            },
            "worker": "a",
        },
    ],
    "retirement.oldTokenTest": [
        {
            "afterDeletion": False,
            "forwarded": False,
            "operation": "init",
            "retired": False,
        },
        {
            "afterDeletion": False,
            "forwarded": True,
            "operation": "invoke",
            "retired": False,
        },
        {
            "afterDeletion": True,
            "forwarded": False,
            "operation": "retire",
            "retired": True,
        },
        {
            "afterDeletion": True,
            "forwarded": False,
            "operation": "invoke",
            "retired": True,
        },
        {
            "afterDeletion": True,
            "forwarded": False,
            "operation": "invoke",
            "retired": True,
        },
    ],
    "review.orderedTest": [
        {
            "operation": "init",
            "outcome": "idle",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
            "status": "absent",
        },
        {
            "operation": "submit",
            "outcome": "created",
            "stage": {
                "tag": "DepartmentLeader",
                "value": {
                    "#tup": [],
                },
            },
            "status": "pending",
        },
        {
            "operation": "provider",
            "outcome": "forbidden",
            "stage": {
                "tag": "DepartmentLeader",
                "value": {
                    "#tup": [],
                },
            },
            "status": "pending",
        },
        {
            "operation": "applicant",
            "outcome": "forbidden",
            "stage": {
                "tag": "DepartmentLeader",
                "value": {
                    "#tup": [],
                },
            },
            "status": "pending",
        },
        {
            "operation": "invoke",
            "outcome": "forbidden",
            "stage": {
                "tag": "DepartmentLeader",
                "value": {
                    "#tup": [],
                },
            },
            "status": "pending",
        },
        {
            "operation": "department",
            "outcome": "allowed",
            "stage": {
                "tag": "Provider",
                "value": {
                    "#tup": [],
                },
            },
            "status": "pending",
        },
        {
            "operation": "invoke",
            "outcome": "forbidden",
            "stage": {
                "tag": "Provider",
                "value": {
                    "#tup": [],
                },
            },
            "status": "pending",
        },
        {
            "operation": "provider",
            "outcome": "allowed",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
            "status": "approved",
        },
        {
            "operation": "invoke",
            "outcome": "allowed",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
            "status": "approved",
        },
    ],
    "review.termsTest": [
        {
            "operation": "init",
            "outcome": "idle",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
            "status": "absent",
        },
        {
            "operation": "staleTerms",
            "outcome": "conflict",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
            "status": "absent",
        },
        {
            "operation": "noConsent",
            "outcome": "invalid",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
            "status": "absent",
        },
        {
            "operation": "wrongAnswer",
            "outcome": "invalid",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
            "status": "absent",
        },
        {
            "operation": "submit",
            "outcome": "created",
            "stage": {
                "tag": "DepartmentLeader",
                "value": {
                    "#tup": [],
                },
            },
            "status": "pending",
        },
    ],
    "slug.reservedTest": [
        {
            "lifecycle": "available",
            "operation": "init",
            "outcome": "idle",
        },
        {
            "lifecycle": "available",
            "operation": "invalid",
            "outcome": "invalid",
        },
        {
            "lifecycle": "listed",
            "operation": "create",
            "outcome": "created",
        },
        {
            "lifecycle": "listed",
            "operation": "create",
            "outcome": "conflict",
        },
        {
            "lifecycle": "listed",
            "operation": "rename",
            "outcome": "conflict",
        },
        {
            "lifecycle": "reserved",
            "operation": "delete",
            "outcome": "allowed",
        },
        {
            "lifecycle": "reserved",
            "operation": "create",
            "outcome": "conflict",
        },
    ],
    "stopreasons.stopReasonTest": [
        {
            "actionName": "none",
            "dedicated": False,
            "kind": "unit",
            "latestHasReason": False,
            "manages": False,
            "nextStopped": False,
            "priorRecords": 0,
            "priorStopped": False,
            "records": 0,
            "role": "member",
            "stopped": False,
            "supplied": False,
            "visible": False,
        },
        {
            "actionName": "cancel",
            "dedicated": False,
            "kind": "unit",
            "latestHasReason": False,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 0,
            "priorStopped": False,
            "records": 0,
            "role": "member",
            "stopped": False,
            "supplied": True,
            "visible": False,
        },
        {
            "actionName": "failure",
            "dedicated": False,
            "kind": "unit",
            "latestHasReason": False,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 0,
            "priorStopped": False,
            "records": 0,
            "role": "member",
            "stopped": False,
            "supplied": True,
            "visible": False,
        },
        {
            "actionName": "confirm",
            "dedicated": False,
            "kind": "unit",
            "latestHasReason": True,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 0,
            "priorStopped": False,
            "records": 1,
            "role": "member",
            "stopped": True,
            "supplied": True,
            "visible": False,
        },
        {
            "actionName": "confirm",
            "dedicated": False,
            "kind": "unit",
            "latestHasReason": True,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 1,
            "priorStopped": True,
            "records": 1,
            "role": "member",
            "stopped": True,
            "supplied": False,
            "visible": False,
        },
        {
            "actionName": "read",
            "dedicated": False,
            "kind": "unit",
            "latestHasReason": True,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 1,
            "priorStopped": True,
            "records": 1,
            "role": "admin",
            "stopped": True,
            "supplied": False,
            "visible": False,
        },
        {
            "actionName": "read",
            "dedicated": True,
            "kind": "unit",
            "latestHasReason": True,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 1,
            "priorStopped": True,
            "records": 1,
            "role": "admin",
            "stopped": True,
            "supplied": False,
            "visible": True,
        },
        {
            "actionName": "read",
            "dedicated": True,
            "kind": "unit",
            "latestHasReason": True,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 1,
            "priorStopped": True,
            "records": 1,
            "role": "auditor",
            "stopped": True,
            "supplied": False,
            "visible": True,
        },
        {
            "actionName": "read",
            "dedicated": True,
            "kind": "unit",
            "latestHasReason": True,
            "manages": True,
            "nextStopped": True,
            "priorRecords": 1,
            "priorStopped": True,
            "records": 1,
            "role": "leader",
            "stopped": True,
            "supplied": False,
            "visible": True,
        },
        {
            "actionName": "read",
            "dedicated": True,
            "kind": "unit",
            "latestHasReason": True,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 1,
            "priorStopped": True,
            "records": 1,
            "role": "leader",
            "stopped": True,
            "supplied": False,
            "visible": False,
        },
        {
            "actionName": "read",
            "dedicated": True,
            "kind": "unit",
            "latestHasReason": True,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 1,
            "priorStopped": True,
            "records": 1,
            "role": "member",
            "stopped": True,
            "supplied": False,
            "visible": False,
        },
        {
            "actionName": "confirm",
            "dedicated": False,
            "kind": "unit",
            "latestHasReason": True,
            "manages": False,
            "nextStopped": False,
            "priorRecords": 1,
            "priorStopped": True,
            "records": 1,
            "role": "member",
            "stopped": False,
            "supplied": False,
            "visible": False,
        },
        {
            "actionName": "read",
            "dedicated": True,
            "kind": "unit",
            "latestHasReason": True,
            "manages": False,
            "nextStopped": False,
            "priorRecords": 1,
            "priorStopped": False,
            "records": 1,
            "role": "admin",
            "stopped": False,
            "supplied": False,
            "visible": True,
        },
        {
            "actionName": "confirm",
            "dedicated": False,
            "kind": "unit",
            "latestHasReason": False,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 1,
            "priorStopped": False,
            "records": 2,
            "role": "admin",
            "stopped": True,
            "supplied": False,
            "visible": False,
        },
        {
            "actionName": "read",
            "dedicated": True,
            "kind": "unit",
            "latestHasReason": False,
            "manages": False,
            "nextStopped": True,
            "priorRecords": 2,
            "priorStopped": True,
            "records": 2,
            "role": "admin",
            "stopped": True,
            "supplied": False,
            "visible": False,
        },
    ],
    "task_reviews.concurrentTabsTest": [
        {
            "audits": 0,
            "operation": "init",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 0,
            "operation": "open",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        0,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 200,
            "tab": 0,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 0,
            "operation": "open",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        0,
                    ],
                    [
                        1,
                        0,
                    ],
                ],
            },
            "status": 200,
            "tab": 1,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 0,
            "operation": "fail",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        0,
                    ],
                    [
                        1,
                        0,
                    ],
                ],
            },
            "status": 409,
            "tab": 0,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 1,
            "operation": "decide",
            "published": True,
            "reader": "alice",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "bob",
                            "publication",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        0,
                    ],
                    [
                        1,
                        0,
                    ],
                ],
            },
            "status": 200,
            "tab": 0,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 1,
            "operation": "decide",
            "published": True,
            "reader": "alice",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "bob",
                            "publication",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        0,
                    ],
                    [
                        1,
                        0,
                    ],
                ],
            },
            "status": 409,
            "tab": 1,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 1,
            "operation": "decide",
            "published": True,
            "reader": "alice",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "bob",
                            "publication",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        0,
                    ],
                    [
                        1,
                        0,
                    ],
                ],
            },
            "status": 409,
            "tab": 0,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 1,
            "operation": "view",
            "published": True,
            "reader": "bob",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "bob",
                            "publication",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        0,
                    ],
                    [
                        1,
                        0,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [
                    {
                        "#tup": [
                            "bob",
                            "publication",
                        ],
                    },
                ],
            },
        },
    ],
    "task_reviews.intermediateTest": [
        {
            "audits": 0,
            "operation": "init",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 0,
            "operation": "record",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "step.approve",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "step.approve",
                        ],
                    },
                ],
            },
        },
        {
            "audits": 0,
            "operation": "record",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                    {
                        "#tup": [
                            "alice",
                            "step.approve",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                    {
                        "#tup": [
                            "alice",
                            "step.approve",
                        ],
                    },
                ],
            },
        },
    ],
    "task_reviews.personalReviewsTest": [
        {
            "audits": 0,
            "operation": "init",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 0,
            "operation": "record",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                ],
            },
        },
        {
            "audits": 0,
            "operation": "record",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "auto",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                ],
            },
        },
        {
            "audits": 0,
            "operation": "record",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "auto",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "notify",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                ],
            },
        },
        {
            "audits": 0,
            "operation": "view",
            "published": False,
            "reader": "bob",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "auto",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "notify",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [],
            },
        },
        {
            "audits": 0,
            "operation": "record",
            "published": False,
            "reader": "bob",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "approve",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "auto",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "notify",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [
                    {
                        "#tup": [
                            "bob",
                            "approve",
                        ],
                    },
                ],
            },
        },
        {
            "audits": 0,
            "operation": "view",
            "published": False,
            "reader": "alice",
            "recorded": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "approve",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "auto",
                        ],
                    },
                    {
                        "#tup": [
                            "bob",
                            "notify",
                        ],
                    },
                ],
            },
            "seen": {
                "#map": [
                    [
                        0,
                        -1,
                    ],
                    [
                        1,
                        -1,
                    ],
                ],
            },
            "status": 0,
            "tab": 0,
            "visible": {
                "#set": [
                    {
                        "#tup": [
                            "alice",
                            "approve",
                        ],
                    },
                ],
            },
        },
    ],
    "taskassignment.handoffTest": [
        {
            "assignee": "",
            "code": 0,
            "done": False,
            "operation": "init",
            "stale": False,
            "whom": "",
        },
        {
            "assignee": "",
            "code": 422,
            "done": False,
            "operation": "assign",
            "stale": False,
            "whom": "outside",
        },
        {
            "assignee": "",
            "code": 422,
            "done": False,
            "operation": "assign",
            "stale": False,
            "whom": "applicant",
        },
        {
            "assignee": "first",
            "code": 200,
            "done": False,
            "operation": "assign",
            "stale": False,
            "whom": "first",
        },
        {
            "assignee": "first",
            "code": 409,
            "done": False,
            "operation": "assign",
            "stale": True,
            "whom": "second",
        },
        {
            "assignee": "first",
            "code": 403,
            "done": False,
            "operation": "decide",
            "stale": False,
            "whom": "second",
        },
        {
            "assignee": "",
            "code": 200,
            "done": False,
            "operation": "assign",
            "stale": False,
            "whom": "",
        },
        {
            "assignee": "second",
            "code": 200,
            "done": False,
            "operation": "assign",
            "stale": False,
            "whom": "second",
        },
        {
            "assignee": "second",
            "code": 403,
            "done": False,
            "operation": "decide",
            "stale": False,
            "whom": "first",
        },
        {
            "assignee": "second",
            "code": 200,
            "done": True,
            "operation": "decide",
            "stale": False,
            "whom": "second",
        },
    ],
    "upstreamquota.sharedTest": [
        {
            "forwarded": 0,
            "now": 0,
            "operation": "init",
            "outcome": "idle",
            "project": "",
            "tat": 0,
        },
        {
            "forwarded": 1,
            "now": 0,
            "operation": "invoke",
            "outcome": "allowed",
            "project": "finance",
            "tat": 1,
        },
        {
            "forwarded": 2,
            "now": 0,
            "operation": "invoke",
            "outcome": "allowed",
            "project": "personal",
            "tat": 2,
        },
        {
            "forwarded": 2,
            "now": 0,
            "operation": "invoke",
            "outcome": "limited",
            "project": "finance",
            "tat": 2,
        },
        {
            "forwarded": 2,
            "now": 1,
            "operation": "tick",
            "outcome": "idle",
            "project": "",
            "tat": 2,
        },
        {
            "forwarded": 3,
            "now": 1,
            "operation": "invoke",
            "outcome": "allowed",
            "project": "personal",
            "tat": 3,
        },
    ],
    "usagereview.orderedTest": [
        {
            "approved": False,
            "caller": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
            "outcome": "idle",
            "stage": {
                "tag": "NamedPerson",
                "value": {
                    "#tup": [],
                },
            },
        },
        {
            "approved": False,
            "caller": {
                "tag": "Provider",
                "value": {
                    "#tup": [],
                },
            },
            "outcome": "forbidden",
            "stage": {
                "tag": "NamedPerson",
                "value": {
                    "#tup": [],
                },
            },
        },
        {
            "approved": False,
            "caller": {
                "tag": "ProjectLeader",
                "value": {
                    "#tup": [],
                },
            },
            "outcome": "forbidden",
            "stage": {
                "tag": "NamedPerson",
                "value": {
                    "#tup": [],
                },
            },
        },
        {
            "approved": False,
            "caller": {
                "tag": "NamedPerson",
                "value": {
                    "#tup": [],
                },
            },
            "outcome": "allowed",
            "stage": {
                "tag": "ProjectLeader",
                "value": {
                    "#tup": [],
                },
            },
        },
        {
            "approved": False,
            "caller": {
                "tag": "NamedPerson",
                "value": {
                    "#tup": [],
                },
            },
            "outcome": "forbidden",
            "stage": {
                "tag": "ProjectLeader",
                "value": {
                    "#tup": [],
                },
            },
        },
        {
            "approved": True,
            "caller": {
                "tag": "ProjectLeader",
                "value": {
                    "#tup": [],
                },
            },
            "outcome": "allowed",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
        },
        {
            "approved": True,
            "caller": {
                "tag": "Provider",
                "value": {
                    "#tup": [],
                },
            },
            "outcome": "conflict",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
        },
        {
            "approved": True,
            "caller": {
                "tag": "NamedPerson",
                "value": {
                    "#tup": [],
                },
            },
            "outcome": "forbidden",
            "stage": {
                "tag": "Finished",
                "value": {
                    "#tup": [],
                },
            },
        },
    ],
    "versionmigration.migrateTest": [
        {
            "approvals": {"#set": []},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                ]
            },
            "last": {
                "environment": "",
                "project": "",
                "requested": 0,
                "resolved": 0,
                "status": 0,
                "target": "",
            },
            "notified": {"#set": []},
            "now": 0,
            "productionDeadline": 0,
            "sandboxDeadline": 0,
        },
        {
            "approvals": {"#set": []},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                ]
            },
            "last": {
                "environment": "",
                "project": "",
                "requested": 0,
                "resolved": 0,
                "status": 0,
                "target": "",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 0,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": []},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                ]
            },
            "last": {
                "environment": "",
                "project": "",
                "requested": 0,
                "resolved": 0,
                "status": 0,
                "target": "",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 1,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": []},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                ]
            },
            "last": {
                "environment": "sandbox",
                "project": "finance",
                "requested": 0,
                "resolved": 1,
                "status": 200,
                "target": "old",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 1,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": []},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                ]
            },
            "last": {
                "environment": "production",
                "project": "finance",
                "requested": 0,
                "resolved": 1,
                "status": 200,
                "target": "old",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 1,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": []},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                ]
            },
            "last": {
                "environment": "production",
                "project": "supply",
                "requested": 1,
                "resolved": 1,
                "status": 200,
                "target": "old",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 1,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": []},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                ]
            },
            "last": {
                "environment": "sandbox",
                "project": "supply",
                "requested": 1,
                "resolved": 1,
                "status": 403,
                "target": "",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 1,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": []},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                ]
            },
            "last": {
                "environment": "sandbox",
                "project": "finance",
                "requested": 2,
                "resolved": 2,
                "status": 403,
                "target": "",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 1,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "",
                "project": "",
                "requested": 0,
                "resolved": 0,
                "status": 0,
                "target": "",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 1,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "sandbox",
                "project": "supply",
                "requested": 2,
                "resolved": 2,
                "status": 200,
                "target": "new",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 1,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "production",
                "project": "supply",
                "requested": 2,
                "resolved": 2,
                "status": 403,
                "target": "",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 1,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "",
                "project": "",
                "requested": 0,
                "resolved": 0,
                "status": 0,
                "target": "",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 2,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "sandbox",
                "project": "finance",
                "requested": 0,
                "resolved": 1,
                "status": 410,
                "target": "",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 2,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "production",
                "project": "finance",
                "requested": 0,
                "resolved": 1,
                "status": 200,
                "target": "old",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 2,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "sandbox",
                "project": "supply",
                "requested": 2,
                "resolved": 2,
                "status": 200,
                "target": "new",
            },
            "notified": {"#set": [{"#tup": ["finance", "sandbox"]}]},
            "now": 2,
            "productionDeadline": 0,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "",
                "project": "",
                "requested": 0,
                "resolved": 0,
                "status": 0,
                "target": "",
            },
            "notified": {
                "#set": [
                    {"#tup": ["finance", "production"]},
                    {"#tup": ["finance", "sandbox"]},
                    {"#tup": ["supply", "production"]},
                ]
            },
            "now": 2,
            "productionDeadline": 4,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "",
                "project": "",
                "requested": 0,
                "resolved": 0,
                "status": 0,
                "target": "",
            },
            "notified": {
                "#set": [
                    {"#tup": ["finance", "production"]},
                    {"#tup": ["finance", "sandbox"]},
                    {"#tup": ["supply", "production"]},
                ]
            },
            "now": 3,
            "productionDeadline": 4,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "production",
                "project": "finance",
                "requested": 0,
                "resolved": 1,
                "status": 200,
                "target": "old",
            },
            "notified": {
                "#set": [
                    {"#tup": ["finance", "production"]},
                    {"#tup": ["finance", "sandbox"]},
                    {"#tup": ["supply", "production"]},
                ]
            },
            "now": 3,
            "productionDeadline": 4,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "",
                "project": "",
                "requested": 0,
                "resolved": 0,
                "status": 0,
                "target": "",
            },
            "notified": {
                "#set": [
                    {"#tup": ["finance", "production"]},
                    {"#tup": ["finance", "sandbox"]},
                    {"#tup": ["supply", "production"]},
                ]
            },
            "now": 4,
            "productionDeadline": 4,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "production",
                "project": "finance",
                "requested": 1,
                "resolved": 1,
                "status": 410,
                "target": "",
            },
            "notified": {
                "#set": [
                    {"#tup": ["finance", "production"]},
                    {"#tup": ["finance", "sandbox"]},
                    {"#tup": ["supply", "production"]},
                ]
            },
            "now": 4,
            "productionDeadline": 4,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {"#set": [{"#tup": ["supply", 2, "sandbox"]}]},
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "sandbox",
                "project": "supply",
                "requested": 2,
                "resolved": 2,
                "status": 200,
                "target": "new",
            },
            "notified": {
                "#set": [
                    {"#tup": ["finance", "production"]},
                    {"#tup": ["finance", "sandbox"]},
                    {"#tup": ["supply", "production"]},
                ]
            },
            "now": 4,
            "productionDeadline": 4,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {
                "#set": [{"#tup": ["finance", 2, "sandbox"]}, {"#tup": ["supply", 2, "sandbox"]}]
            },
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["finance", 2, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "",
                "project": "",
                "requested": 0,
                "resolved": 0,
                "status": 0,
                "target": "",
            },
            "notified": {
                "#set": [
                    {"#tup": ["finance", "production"]},
                    {"#tup": ["finance", "sandbox"]},
                    {"#tup": ["supply", "production"]},
                ]
            },
            "now": 4,
            "productionDeadline": 4,
            "sandboxDeadline": 2,
        },
        {
            "approvals": {
                "#set": [{"#tup": ["finance", 2, "sandbox"]}, {"#tup": ["supply", 2, "sandbox"]}]
            },
            "grants": {
                "#set": [
                    {"#tup": ["finance", 1, "production"]},
                    {"#tup": ["finance", 1, "sandbox"]},
                    {"#tup": ["finance", 2, "sandbox"]},
                    {"#tup": ["supply", 1, "production"]},
                    {"#tup": ["supply", 2, "sandbox"]},
                ]
            },
            "last": {
                "environment": "sandbox",
                "project": "finance",
                "requested": 2,
                "resolved": 2,
                "status": 200,
                "target": "new",
            },
            "notified": {
                "#set": [
                    {"#tup": ["finance", "production"]},
                    {"#tup": ["finance", "sandbox"]},
                    {"#tup": ["supply", "production"]},
                ]
            },
            "now": 4,
            "productionDeadline": 4,
            "sandboxDeadline": 2,
        },
    ],
    "invocationevidence.invocationEvidenceTest": [
        {
            "basis": "manual",
            "calls": {"#set": []},
            "operation": "none",
            "previous": {"#set": []},
            "release": 1,
            "request": 0,
            "responseCode": 0,
        },
        {
            "basis": "manual",
            "calls": {"#set": [{"#tup": [1, 200, 1, "manual"]}]},
            "operation": "invoke",
            "previous": {"#set": []},
            "release": 1,
            "request": 1,
            "responseCode": 200,
        },
        {
            "basis": "automatic",
            "calls": {"#set": [{"#tup": [1, 200, 1, "manual"]}]},
            "operation": "publish",
            "previous": {"#set": [{"#tup": [1, 200, 1, "manual"]}]},
            "release": 2,
            "request": 0,
            "responseCode": 0,
        },
        {
            "basis": "automatic",
            "calls": {"#set": [{"#tup": [1, 200, 1, "manual"]}, {"#tup": [2, 502, 2, "automatic"]}]},
            "operation": "invoke",
            "previous": {"#set": [{"#tup": [1, 200, 1, "manual"]}]},
            "release": 2,
            "request": 2,
            "responseCode": 502,
        },
        {
            "basis": "automatic",
            "calls": {
                "#set": [
                    {"#tup": [1, 200, 1, "manual"]},
                    {"#tup": [2, 502, 2, "automatic"]},
                    {"#tup": [3, 403, 0, "unrecorded"]},
                ]
            },
            "operation": "invoke",
            "previous": {"#set": [{"#tup": [1, 200, 1, "manual"]}, {"#tup": [2, 502, 2, "automatic"]}]},
            "release": 2,
            "request": 3,
            "responseCode": 403,
        },
    ],
}
