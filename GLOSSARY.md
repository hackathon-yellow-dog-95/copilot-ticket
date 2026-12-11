# Ticketing

A helpdesk where people raise problems or requests and support staff track them through to resolution.

## People

**User**:
Anyone with an account who can sign in. Every **User** has exactly one **Role**: **Customer** or **Agent**.
_Avoid_: Account, member

**Role**:
What a **User** is allowed to do: **Customer** or **Agent**.
_Avoid_: Permission level, user type

**Customer**:
A **User** whose **Role** lets them see and act only on the **Tickets** for which they are the **Requester**.
_Avoid_: End user, client, member, standard user

**Agent**:
A **User** whose **Role** lets them see, work on and resolve every **Ticket**.
_Avoid_: Support, technician, admin, staff

**Requester**:
The **User** a **Ticket** was raised for. It can be a **Customer** or an **Agent**, and every **Ticket** has exactly one.
_Avoid_: Reporter, creator, owner

**Deactivated**:
A **User** who can no longer sign in but whose **Tickets** and **Comments** remain. Users are never deleted.
_Avoid_: Deleted, banned, disabled

## Tickets

**Ticket**:
A single problem or request raised for a **Requester**, tracked from **Open** until **Closed**. It is identified to people by its **Ticket Number**.
_Avoid_: Issue, case, incident, request

**Ticket Number**:
The sequential number, shown as `#42`, that people use to refer to a **Ticket**.
_Avoid_: Ticket ID, reference

**Assignee**:
The one **Agent** currently responsible for a **Ticket**, if any.
_Avoid_: Owner, handler

**Status**:
Where a **Ticket** is in its lifecycle: **Open**, **In Progress**, **Resolved** or **Closed**.
_Avoid_: State, stage

**Open**:
The **Status** of a **Ticket** that is waiting for an **Agent** to work on it.
_Avoid_: New, pending

**In Progress**:
The **Status** of a **Ticket** that an **Agent** is actively working on. An **In Progress** **Ticket** always has an **Assignee**.

**Resolved**:
The **Status** in which an **Agent** considers the **Ticket** answered. It can still be **Reopened**.

**Reopen**:
Returning a **Resolved** **Ticket** to **Open**, either explicitly by its **Requester** or by the **Requester** adding a **Comment** to it.

**Closed**:
The final **Status**. A **Closed** **Ticket** can never change **Status** again.
_Avoid_: Done, archived

**Priority**:
How urgently a **Ticket** needs attention: Low, Medium, High or Urgent.
_Avoid_: Severity, urgency

**Comment**:
A timestamped message written by a **User** on a **Ticket**.
_Avoid_: Reply, note, message

**Ticket Event**:
A system-recorded change to a **Ticket**'s **Status**, **Priority** or **Assignee**, shown in its **Timeline**. It is not a **Comment**.
_Avoid_: Activity, audit entry, log

**Timeline**:
The chronological list of a **Ticket**'s **Comments** and **Ticket Events**.
_Avoid_: History, feed
