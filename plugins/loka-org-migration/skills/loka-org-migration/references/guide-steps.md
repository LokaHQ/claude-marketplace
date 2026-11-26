# Claude org migration: the steps, by stage

Part of the Loka Claude Migration Toolkit. Brought to you by [Loka](https://www.loka.com/).
Not affiliated with or endorsed by Anthropic.

This is the working version of Loka's Claude Org Migration Guide. The guide is the
full reference. When this file and the guide disagree, the guide wins: say so and
point the person to it.

Roles: **Primary Owner** (owns the old org), **Owner** (any Owner-role account),
**Member** (moving their own chats and projects), **Resource owner** (made a shared
item; organization skills and plugins are rebuilt by the Primary Owner), **Engineer** (helps run the pull script, only if the Primary Owner asks). Loka provides the guide and the toolkit; it isn't a
role in the move. The client's Primary Owner coordinates the move.

Routes. Option A or B, with or without the Compliance API, gives four routes:
**A-Export** (Option A, data export only), **A-API** (Option A with the Compliance API),
**B-API** (Option B with the Compliance API) and **B-Own** (Option B without the
Compliance API; people use their own exports).

Find your part. Ask the Primary Owner which route the organization chose, then read only:
- **Primary Owner:** Stages 0, 1, 2 (2A on A-Export, 2B on A-API and B-API, 2C except
  on B-Own), 3 and 5; for their own chats and projects, also Stage 4.
- **Owner:** Stage 1 (settings) and Stage 3 (design systems).
- **Resource owner:** Stage 3 ("If you're a Resource owner"). A-Export, A-API, B-API:
  the Primary Owner sends their data (2C). B-Own: they export their own first (Stage 4,
  Step 1).
- **Member:** Stage 4. A-Export and A-API: the Primary Owner sends their data; they first
  save their original project files and artifacts (Step 1, Important), then start at Step 2. B-API and B-Own: Step 1 only if they want their private content.
- **Engineer:** only if the Primary Owner isn't comfortable running the script and asks
  for help (2B, and the final pull in Stage 5).

Terms:
- **Final pull:** the last data collection just before people stop using the old org
  (Stage 5). With the Compliance API, the script reruns with --resume and fetches only
  what changed. On B-Own there's nothing to pull.
- **Scope:** a permission attached to a Compliance API key, ticked when the key is
  created and fixed after that.
- **Parent and linked organizations:** on Enterprise, several orgs can sit under one
  parent. Turning on the Compliance API applies to all of them; a key can cover the
  parent or one org. A key for the old org alone is enough for a migration.
- **Compliance access key vs Admin API key:** the Compliance access key only reads data
  through the Compliance API, which rejects Admin API keys. An Admin API key manages the
  org, for example uploading plugins through the Plugins API.
- **Cowork and Claude Code sessions:** work done with Claude's agent tools, saved as
  session transcripts, not chats. Only the Compliance API returns them.
- **frames and light_metadata:** two of the export's zips. frames holds every artifact
  and Claude Doc; light_metadata holds users.json and login_history.json.
- **Design system:** a saved set of colors, fonts and components Claude uses for designs,
  slides and other artifacts. Owners see them under Organization settings → Artifacts →
  Design systems.
- **Claude Doc:** a document written and edited with Claude, with tabs and comments; a
  kind of artifact.
- **Built-in roles:** Primary Owner, Owner, Admin and User; most Members have User.

Do the stages in order. The one exception: Stage 4 can run at the same time as Stage 3.

Toolkit, provided by Loka to the Primary Owner: **loka-claude-export-viewer.html** (the Claude Export Viewer), **loka_compliance_pull.py**
(the Compliance API pull script, for the Primary Owner or an Engineer they trust), and this skill.

## Rules for the whole move

Nothing can be imported into Claude: the export and the Compliance API only read data
out, so everything is rebuilt by hand. These rules keep that rebuild small and stop
anything being rebuilt twice:

- **One data source.** With the Compliance API, hand people only their API folders;
  the export, if run, is the Primary Owner's own cross-check. Never give anyone both,
  or every chat appears twice.
- **Only the creator rebuilds.** Each person rebuilds only what they created. Projects
  shared with them are rebuilt and re-shared by their creator; the Primary Owner does
  org-wide items and anything whose creator has left.
- **One list.** shared-items.csv (from the pull script, or made by hand) gives every
  shared item one rebuilder and, once done, its new link.

1. **Don't delete anything until the final pull.** Deleted content isn't in the export.
   The Compliance API still lists a chat a person deleted, with a deletion date but no
   content; chats removed by retention settings aren't listed at all.
2. **Remove old accounts last.** Removing an account doesn't delete its data, but the
   person loses access to their artifacts, and others lose access to their private
   projects and shared chats. Projects they shared stay available to the people they
   were shared with. Re-adding someone with the same email restores their chats,
   projects and skills.
3. **Keep everyone's data private.** Never share the full export or the Compliance API
   key. Each Member gets only their own files. Never put a full organization export
   into a Claude chat: the Primary Owner opens it in the Claude Export Viewer on their computer.
4. **Option B means no organization export.** The organization data export always
   contains every person's private chats. Under Option B use the pull script in shared
   mode, or let each Resource owner rebuild from their own export.

## Stage 0. Before you start (Primary Owner)

- [ ] Check what moves: project name, description, instructions and knowledge files are
      rebuilt by hand. Chats are read-only records. Files Claude created must be
      downloaded from the original chat. Deleted items are gone.
- [ ] Choose Option A (everything: the Primary Owner exports all data, then hands each
      Member their part) or Option B (shared content only: projects shared with the
      organization or with named people, published artifacts, and organization skills,
      plugins and settings; Members export their own private content if they want it).
- [ ] Decide on the Compliance API (Enterprise only). With Option A it returns everything
      the data export does, plus original project files where available, files Claude
      created and Cowork or Claude Code sessions, and can fetch only what changed for the
      final pull. So the export is optional, a cross-check for the Primary Owner only; the
      only the export keeps Claude Docs comments, and the API also drops each doc's title and tab names. With Option B it replaces the data export: shared-only mode pulls only shared
      projects and artifacts, so the Primary Owner never holds private content. If those
      aren't needed, the data export (Option A) or each Resource owner's own export
      (Option B) is simpler.
- [ ] The two choices give four routes. On every route the Primary Owner sets up the new
      org and rebuilds organization skills and plugins, Resource owners rebuild their
      shared items (Stage 3) and Members rebuild their own projects (Stage 4).
      - A-Export (Option A, data export only): 2A export, 2C one file per Member, fresh export for the
        final pull. The Primary Owner holds everyone's chats.
      - A-API (Option A with the Compliance API): 2B full mode, 2C one folder per Member; the export is
        optional, the Primary Owner's cross-check. Final pull reruns the script with --resume, which fetches only what
        changed. The Primary
        Owner holds everyone's chats.
      - B-API (Option B with the Compliance API): no organization export. 2B shared-only mode, each Resource
        owner gets their own folder (2C). Members export their own private content in
        Stage 4 if they want it. The Primary Owner holds shared content only.
      - B-Own (Option B without the Compliance API): no export and no pull. Resource owners rebuild from
        their own export and the old pages; Members export their own private content if
        they want it. The Primary Owner holds no one's chats.

## Stage 1. Prepare (Primary Owner, or any Owner for organization settings)

- [ ] Agree the plan. Tell people the move is coming and ask them not to delete chats or
      projects until the final pull. Option A: get sign-off from legal or HR. With the
      Compliance API under Option B, get the same sign-off, since its key can still read
      every chat. Option B: the Primary Owner or any Owner turns on "Allow members to export their own data" (Organization
      settings → Data and privacy → Data management), since Members export their own
      private content, and without the Compliance API Resource owners also rebuild from
      their own exports.
- [ ] If using the Compliance API, turn it on now (Organization settings → API). Local
      Cowork and Claude Code transcripts are only captured while it's on.
- [ ] Prepare the new org. All of this is done by hand in Organization settings: nothing
      is copied from the old org, and Anthropic's docs describe no API for these
      settings. Two exceptions: plugins (and skills wrapped in a plugin) can be synced
      from a GitHub or GitLab repository or uploaded and assigned to groups with the
      Plugins API (beta, Enterprise only, Admin API key from the Primary Owner, scope
      write:plugins); groups can come from the identity provider (such as Okta or Microsoft Entra ID)
      through SCIM, which syncs users and groups automatically.
  - [ ] Organization settings → Capabilities: turn on Cloud code execution and file creation.
  - [ ] Organization settings → Plugins & skills → Policy: turn on Skills; match the old
        org's choices for user-created skills, sharing, groups and publishing. Set
        Publishing explicitly: on Enterprise, if none was chosen, it changes to Open on
        November 4 for orgs with skill and plugin security scanning on.
  - [ ] Upload this skill: Organization settings → Plugins & skills → Add → Upload a skill.
        Or each person adds Loka's marketplace, github.com/LokaHQ/loka-plugins, under
        Customize → Plugins and installs Loka Org Migration, which then updates itself.
  - [ ] Organization settings → Artifacts: turn on Artifacts and the templates people used.
        Match External sharing and Email invitations outside your organization to your policy.
        Turn on the Design systems template too. On Enterprise, Motion and Dashboards are
        off by default.
  - [ ] Create the same groups as the old org. In each group's visibility settings, turn
        on "Share resources with this group", or skills can't be shared with it.
- [ ] Run a pilot with one or two people and a few projects. Check the export includes
      every knowledge file (in Loka's test, Word files came through as text but a PDF was
      missing) and that the viewer opens it.

## Stage 2. Get the data out (Primary Owner; an Engineer helps with 2B only if asked)

- A-Export (Option A, data export only): do 2A, then 2C (from the data export).
- A-API (Option A with the Compliance API): do 2B in full mode, then 2C (from the script); 2A is
  then optional, a cross-check only the Primary Owner keeps. People get their API
  folders only.
- B-API (Option B with the Compliance API): skip 2A. Do 2B in shared-only mode, then give each
  Resource owner only their own people/<email> folder (as in 2C, from the script), so
  they can rebuild their shared items in Stage 3.
- B-Own (Option B without the Compliance API): skip 2A, 2B and 2C. Resource owners rebuild from
  their own export (Stage 4, Step 1).

**2A. Export the old org in Organization settings (Option A only)**
- [ ] Old org, Primary Owner account: Organization settings → Data and privacy → start
      the data export. It arrives as a manifest .json file that lists one download link
      per zip: conversations, projects, light_metadata and frames. Only the Primary Owner,
      signed in to Claude, can download them. Each link expires 24 hours after it's created
      and can stop working once used, so download each zip completely the first time.
      First let the browser download multiple files from claude.ai: a blocked download
      still uses up its link. Links can't be renewed: if one fails, run a new export.
- [ ] Put every zip in one folder (no need to unzip them for the viewer). Together they hold conversations.json,
      users.json, a projects folder (one .json per project, knowledge files as text) and
      frames (everyone's artifacts and Claude Docs, private ones included). Never hand any
      of it out whole, and never upload it to a Claude chat.
- [ ] Open the Claude Export Viewer (loka-claude-export-viewer.html) in a browser, click
      **Open folder** and choose that folder. The viewer shows chats, projects and
      artifacts; use the All users list to see one person at a time.

**2B. Compliance API (optional, Enterprise)**
- [ ] Before you start: the old org is on Claude Enterprise; the Primary Owner turns the
      API on, which applies to every org linked under the parent (an Owner can then do
      this for their own org); there is a secure place to
      store the data, since it holds every person's chats and files; nobody deletes chats
      or projects until the final pull. Whoever runs the script needs Python 3.8 or newer. On a Mac
      with Python from python.org, they run Install Certificates.command (in Applications >
      Python 3.x) once first, or every request fails with a certificate error.
- [ ] Create a read-only key: tick read:compliance_user_data and read:compliance_org_data
      (and read:compliance_activities to read the Activity Feed). A key for the parent
      org covers every linked org; a key for one org covers only that one. Never tick
      delete:compliance_user_data. The key starts with sk-ant-api01- and is shown only
      once. Store it in a password manager or secrets vault. Never paste it into chat,
      email or a shared document: paste it only at the script's hidden prompt. If it's ever
      pasted anywhere else, delete it and create a new one.
- [ ] Decide who runs the script. Whoever runs it holds the key, and the output folder,
      with every person's chats and files, ends up on their computer. If an Engineer runs
      it, the data sits on the Engineer's machine, not the Primary Owner's. Where possible
      the Primary Owner runs it on their own company computer, with an Engineer guiding
      them on a call. If an Engineer runs it, include them in the legal or HR sign-off,
      use a company-managed computer with an encrypted disk, and have them hand the
      folder to the Primary Owner through a secure channel and delete their copy.
- [ ] The Primary Owner (or the Engineer) runs the toolkit's script on their own machine, first
      `python3 loka_compliance_pull.py --check`, then
      `python3 loka_compliance_pull.py --mode full --out ./migration-data`
      (or `--mode shared` for Option B). Each command asks for the key at a hidden
      prompt, so it stays out of the shell history. Full mode also saves each person's
      Cowork and Claude Code session transcripts; shared-only mode doesn't.
- [ ] If it fails: a 403 means the key is missing read:compliance_user_data or
      read:compliance_org_data (create a new key, since
      scopes can't be changed). Admin API keys are rejected. A 404 can mean the key wasn't
      sent or the path is wrong. Data missing from the results was probably created in a
      different organization from the one the key covers.
- [ ] The requests the script makes, in order, and how shared-only mode limits them, are in
      the guide's Reference, under "Compliance API requests (for the Engineer)".
- [ ] How shared-only mode decides what's shared: chats are skipped, but pages published from
      a chat still come through the code artifacts list. projects are kept by their collaborators
      (an organization entry, or named users). Don't rely on is_private alone: it is true
      for both named-people and private projects. Artifacts are kept when read_mode isn't
      owner. The key could still read everything; an admin can check the Activity Feed in
      claude.ai admin settings, where API reads appear as compliance_api_accessed
      events with the ID of the key (how much detail each entry shows isn't confirmed
      yet). The script doesn't pull organization skills, plugins
      or settings, in either mode; the Primary Owner copies those in Stage 3.
- [ ] Watch-outs: Word files in project knowledge come back as plain text. PDFs usually
      come back as the original, but some are extracted text only. Other files can be
      extracted text, and images can be processed copies. Ask Resource owners to keep
      their original files.
- [ ] Read SUMMARY.md in the output folder and work through its "Check by hand" list.

**2C. Give each person their own data**
A-Export and A-API: each Member gets their own data. B-API: only
Resource owners get a folder, holding just their shared items.
- [ ] From the export: in the Claude Export Viewer, with the export folder open, click
      **Save everyone's files**. That saves one zip with an export_<email>.json per person,
      holding only their chats, projects and artifacts. Or pick one person and click
      **Save this person's files**. Send each Member only their own file, plus the viewer.
- [ ] From the script: each person already has a folder under people/, with a
      for-the-viewer folder inside (conversations, projects, artifacts and users files).
      There is no separate folder for shared items: each shared project and artifact sits
      in its creator's folder, and shared-items.csv lists them with that folder.
      The Member opens the viewer, clicks Open folder and chooses their own folder. Their sessions show in the viewer as chats named
      like "[Cowork] 2026-07-09 14:02". Check each folder against the people list
      (people.json). Each Member rebuilds the projects they created from their folder in
      Stage 4, uploading the original files instead of copying text. Shared items are
      rebuilt in Stage 3 by their Resource owner, or by the Primary Owner if the creator
      has left.
- [ ] Send each person only their own files, plus the Claude Export Viewer. Point each
      Member to Stage 4, Step 2; under Option B, point each Resource owner to Stage 3.

## Stage 3. Rebuild shared resources (Primary Owner with each Resource owner, and an Owner for design systems)

People can start Stage 4 at the same time.

Organization skills, plugins, settings and groups aren't in the data export or the
Compliance API pull. Get them from the old org's settings pages, the original .zip
files, the repository or the Plugins API (see the checklist below).

Who rebuilds: each Resource owner rebuilds their own shared projects, artifacts and
design systems, so they stay the creator and keep control (whoever creates an item in
the new org is its creator; there's no documented way to hand it over later). The
Primary Owner rebuilds only organization-wide items and items whose Resource owner has
left (see "What the Primary Owner does" below).
Sharing doesn't carry over: every rebuilt project starts private, so share it again.
Nothing stops duplicates: agree one rebuilder per shared item. The Primary Owner never
rebuilds private projects.
- A-Export and A-API: each Resource owner rebuilds their
  shared items from their own data (2C); the Primary Owner rebuilds those whose creator
  has left, from the full export or the API folders.
- B-API (Option B with the Compliance API): each Resource owner rebuilds their shared items
  from their own folder of the shared-only pull (2C); the Primary Owner rebuilds those
  whose creator has left.
- B-Own (Option B without the Compliance API): the
Primary Owner doesn't export anything; each shared project and published artifact is
rebuilt by its Resource owner, from their own export (Stage 4, Step 1) and the old page.
If the Resource owner has left, the Primary Owner rebuilds the project from the old
project page: projects shared with the org or with named people stay open to those
people after the creator is removed. For a published artifact whose creator is leaving,
the Primary Owner exports it from its page before old accounts are removed. If the
Primary Owner isn't among the people a shared project is open to, its creator adds them
before leaving.

If you're a Resource owner, in order:
1. Get your data: A-Export or A-API, the Primary Owner sends it (2C); B-API, your folder
   from the shared-only pull (2C); B-Own, export it yourself (Stage 4, Step 1).
2. Open it in the Claude Export Viewer (Stage 4, Step 2).
3. Get your rows of the shared items list from the Primary Owner.
4. Rebuild each item you created (checklist below): shared projects, published
   artifacts, design systems, and skills and plugins shared between people.
5. Share each one again with the same people or groups; for a design system, add an Owner.
6. Add each new link to your row of the shared items list.
7. Then move your own private chats and projects in Stage 4.

What the Primary Owner does in Stage 3:
- [ ] Run the shared items list: one rebuilder per row of shared-items.csv (or the list
      made by hand, with the same columns), send each Resource owner their rows, add each
      new link when done. Without the Compliance API, ask every Member which
      projects they created and shared, and with whom.
- [ ] Make sure each Resource owner has what they rebuild from. A-Export and A-API: their own data
      from 2C. B-API: their folder from the shared-only pull
      (2C). B-Own: their own export, which they get themselves.
- [ ] Rebuild organization skills and plugins and set Default access (below).
- [ ] Check that the settings and groups set up in Stage 1 match the old org.
- [ ] As an Owner, share each rebuilt design system with everyone and set the default.
- [ ] Rebuild shared items whose Resource owner has left, from the full export, their
      API folder or the old project page, then give the right people Can edit.
- [ ] Rebuild nothing else: shared items whose Resource owner is still here are theirs,
      and private projects are rebuilt only by their owner, in Stage 4.

Everyone in Stage 3:

- [ ] Organization skills: Inventory → Source "Your organization" → get each .zip from
      its Resource owner, or rebuild it from View details and files → upload in the new
      org → set Default access. Skills uploaded on their own, outside a plugin, aren't in
      the Plugins API. A skill meant for
      one team only: bundle it into a plugin and assign the plugin to that group.
- [ ] Or sync skills and plugins from a private GitHub or GitLab repository (plugin
      marketplace): Organization settings → Plugins & skills → Add → Sync from GitHub or
      GitLab. If the old org already syncs one, sync the same repository; nothing is
      re-uploaded, and later pushes update the org automatically.
- [ ] Skills shared between people: each Resource owner uploads their own copy under
      Customize → Skills and shares it again.
- [ ] Plugins: add them in the new org and assign them to groups. A key with
      read:compliance_org_data can list and download them through the Plugins API (each
      call needs the anthropic-beta: ce-plugins-2026-09-01 header and counts against the
      Admin API's rate limits, not the Compliance API's). Per the docs, owner_type=user
      also lists Members' personal plugins; check it in a pilot. The pull script doesn't call this API. If a plugin's
      original .zip is lost, ask its creator for the files, or have an Engineer download it
      this way.
- [ ] Design systems: the Compliance API can download them (List code artifacts, type
      claude_design_systems): one zip of project files per version, in the creator's
      folder. Each Resource owner recreates theirs and adds an Owner, for example
      the Primary Owner, in the design system's Share dialog, with the highest access
      level it offers; the Owner shares it with everyone and sets the default.
- [ ] Shared projects: list them with their collaborators; the Resource owner rebuilds
      each, or the Primary Owner if the creator has left (same steps as Stage 4, Step 4, after opening their data in the viewer as in Stage 4,
      Step 2) and shares it with the same people or groups.
- [ ] Published artifacts: Organization settings → Artifacts → Published artifacts; the
      Primary Owner sends each Resource owner their list; each exports from the artifact
      page or takes them from their API folder (2C), then rebuilds and re-shares. Each
      Resource owner adds the new link to their row of the shared items list, and the
      Primary Owner sends people the new links.
- [ ] Claude Docs: the data export (2A) has each doc in the frames zip as page.md with
      its comments.json. The Compliance API returns one .docx per tab that holds text (beta),
      without comments or edit history, and without the doc's title or tab names. Start a
      new doc from it and share it again. Docs
      can't be shared outside the organization yet.
- [ ] Organization settings: copy them by hand, page by page, or read the settings in
      force with GET /v1/compliance/organizations/{org_uuid}/settings
      (read:compliance_org_data); the pull script doesn't call it. Connected apps: each Member
      connects their own again.
- [ ] Groups: set up by hand in Stage 1, from the old org's groups list, or synced from
      the identity provider through SCIM (Organization settings → User provisioning).

## Stage 4. Get your own work back (Member)

First ask the Primary Owner which option the organization chose (A or B), and whether
your data comes from the data export or the Compliance API.

- [ ] Step 1. Get your data. Option A: the Primary Owner sends your own data, either
      export_<your email>.json from the data export or a Compliance API folder named
      with your email.
      Option B: if you want your private chats and projects, export them yourself (Resource
      owners without the Compliance API must, since they rebuild their shared items from
      it) in a web
      browser or the Claude desktop app (the mobile apps can't export): old org →
      Settings → Privacy → Export data. If there's no Export data button, an Owner must
      turn on "Allow members to export their own data" (Organization settings → Data and
      privacy → Data management). The email
      link downloads a manifest (.json) listing 4 zips (light_metadata, projects, frames,
      conversations), each with its own link: download all 4 into one folder, no need to
      unzip them to open them in the viewer. Each link works once, so allow the browser to download multiple files first;
      a blocked download still uses the link up. Your export has your chats in full, your
      projects with instructions but not their files' contents (PDFs aren't even listed),
      and your artifacts by
      title only (no page or doc content), so download project files and artifacts you
      want to keep from the old org before your account is removed.
- [ ] Step 2. On A-Export or A-API, first save your original project files and
      artifacts from the old org (the Important note in Step 1). Then open your data in
      the Claude Export Viewer (from the Primary Owner or the toolkit's public repository): Open folder for a Compliance API
      folder (named with your email) or the folder with your own 4 export zips, Open files
      for export_<email>.json. Or ask this skill for a personal viewer with
      your data already inside. Optional: attach your own file to a new chat (unzip the conversations or
      projects zip first) and ask Claude
      to lay it out (one chat word for word with a handover note, or one project's parts).
      Claude only reads the file: nothing is created in the new org, and it can't notice a
      file the export left out. Never attach the organization's full export.
- [ ] Step 3. Look through your chats and projects; note the ones you still use. To keep
      all old chats searchable, ask this skill (installed in Stage 1; if it isn't there,
      add Loka's marketplace under Customize → Plugins and install Loka Org Migration),
      in a chat in the new org, to write one file per chat; upload them to
      one private project, for example "Old org archive".
- [ ] Step 4. Rebuild only the projects you created (not ones shared with you) in the new org: New project → name → description →
      Create project → instructions → upload files → check → Share. This skill can make a
      checklist with every part ready to paste: attach the .json files from your export's
      projects zip (unzipped first), or projects.json from your Compliance API
      for-the-viewer folder, and your conversations.json. Upload the original files
      where you have them, from your Compliance API folder or downloaded from the old
      project.
- [ ] Step 5. Continue an old chat, only for chats you're actively working on: copy it
      with Copy as Markdown, paste it into a new chat (inside the rebuilt project if it
      belonged to one; the data export doesn't record this; Compliance API chat files do, as project_id, in
      each chat's file under chats/)
      with the opening line. Give the new chat a clear name with the
      original date, for example "Q3 pricing analysis (continued from Sept 2026)". This
      skill can prepare it.

## Stage 5. Close out (Primary Owner, and the Engineer for the final pull if they run the script)

- [ ] Final pull just before people stop using the old org.
      - A-Export (Option A, data export only): a fresh export, then new per-person files as
        in 2C.
      - B-Own (Option B without the Compliance API): nothing to pull; Members who want their
        latest private chats export again themselves.
      - A-API and B-API:
      `python3 loka_compliance_pull.py --mode <same mode> --out <same folder> --resume`.
      A renamed chat may not come back, so a few titles can be out of date. Run it with
      --resume again once people have stopped publishing, since anything published while
      the earlier pull was running can be skipped.
      - Hand over the new files the same way as 2C. People replace their earlier file or
        folder with the new one and don't load both, or every chat appears twice.
- [ ] Keep both orgs running for a few weeks.
- [ ] Tell people: sign in to the new org, reconnect their apps; skills, plugins and
      design systems are ready; shared items have new links; old chats are files only.
- [ ] Remove old accounts last, after the final pull and after Resource owners have
      rebuilt their artifacts and every row of shared-items.csv has a new link. Pull the
      people list first, since removed users drop out
      of it at once (people.json from the pull script; with the data export only, keep
      users.json from the final export; on B-Own, note the
      member list in the old org's Organization settings instead). Then delete the Compliance API key, and keep or delete the
      downloaded data according to company policy.
