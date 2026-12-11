# Issue tracker: GitHub

Issues and specs live in GitHub Issues for `hackathon-yellow-dog-95/copilot-ticket`. Use the `gh` CLI from this clone.

## Conventions

- Create: `gh issue create --title "..." --body "..."`. Use a heredoc for multiline bodies.
- Read: `gh issue view <number> --json number,title,body,labels,comments`.
- List: `gh issue list --state open --json number,title,body,labels,comments`, with appropriate label and state filters.
- Comment: `gh issue comment <number> --body "..."`.
- Apply or remove labels: `gh issue edit <number> --add-label "..."` or `--remove-label "..."`.
- Close: post the explanation with `gh issue comment`, then use `gh issue close`. On an already-closed issue, `gh issue close --comment` drops the comment while exiting successfully.

Infer the repository from the remote. Before the first issue creation in a session, verify the target with `gh repo view --json nameWithOwner`; confirm with the user if it differs from this repository. File issues in the user's repository, not the skills' upstream repository.

## Parent issues and blockers

With gh 2.94+, create a sub-issue using `gh issue create --parent <parent> ...`, or attach one with `gh issue edit <parent> --add-sub-issue <child>`.

For older gh versions, use `gh api --method POST repos/{owner}/{repo}/issues/<parent>/sub_issues -F sub_issue_id=<child-db-id>`. If sub-issues are unavailable, add the child to a task list in the parent and put `Part of #<parent>` at the top of the child body.

Use native issue dependencies for blockers: `gh issue create --blocked-by <n>,<n> ...` or `gh issue edit <child> --add-blocked-by <blocker>` (gh 2.94+).

For older gh versions, use `gh api --method POST repos/{owner}/{repo}/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`. Obtain numeric database IDs with `gh api repos/{owner}/{repo}/issues/<n> --jq .id`; these differ from issue numbers and node IDs. If dependencies are unavailable, put `Blocked by: #<n>, #<n>` at the top of the child body.

A ticket is unblocked when every blocker is closed. Count open blockers with `gh api repos/{owner}/{repo}/issues/<n> --jq .issue_dependencies_summary.blocked_by`. When using `gh issue view <n> --json blockedBy`, filter for OPEN issues because the result also includes closed blockers.

## Pull requests as a triage surface

**PRs as a request surface: no.** Set to `yes` to treat external PRs as feature requests during triage.

When enabled, use the same labels and states as issues:

- Read: `gh pr view <number>`, `gh pr view <number> --comments`, and `gh pr diff <number>`. Off a TTY, `--comments` prints only comments, not the body.
- List external PRs: `gh api --paginate 'repos/{owner}/{repo}/pulls?state=open' --jq '.[] | select(.author_association | IN("OWNER","MEMBER","COLLABORATOR") | not) | {number, title, author: .user.login, author_association, labels: [.labels[].name]}'`.
- Comment, label, close: `gh pr comment`, `gh pr edit --add-label`/`--remove-label`, `gh pr close`.

Issues and PRs share a number space. Resolve ambiguous numbers with `gh pr view <number>`, falling back to `gh issue view <number>`.

## Skill operations

When a skill says to publish to the issue tracker, create a GitHub issue. When it says to fetch a ticket, read the corresponding issue.

## Wayfinding operations

For `/wayfinder`, the map is an issue labelled `wayfinder:map` containing Notes, Decisions-so-far, and Fog. Child tickets link to it as sub-issues and use `wayfinder:<type>` labels (`research`, `prototype`, `grilling`, or `task`). If sub-issues are unavailable, use the parent task list and `Part of` convention above.

The frontier is the map's open child issues with no assignee and no open blocker, in map order; select the first:

`gh api --paginate repos/{owner}/{repo}/issues/<map>/sub_issues --jq '.[] | select(.state == "open" and (.assignees | length) == 0 and .issue_dependencies_summary.blocked_by == 0) | "#\(.number) \(.title)"'`

Without sub-issues, read the map's task list and exclude tickets with an assignee or an open issue in their `Blocked by` line.

Claim with `gh issue edit <n> --add-assignee @me` as the session's first write. Resolve by commenting with the answer, closing the ticket, and appending a gist and link to the map's Decisions-so-far.
