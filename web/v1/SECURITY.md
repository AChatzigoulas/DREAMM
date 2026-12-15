# DREAMM frontend renderer security

- Presentation selection is an allowlist (`classic`, `modern`), never a template
  path. It changes no submission, publication or authorization data. Modern also
  requires local preview or Apache-authenticated `REMOTE_USER`; client-supplied
  `HTTP_REMOTE_USER` does not qualify. There is no shared session presentation
  preference: Modern must be explicitly requested on each development page and
  its forms/redirects. Classic exposes no development entry or switch, even for
  an authenticated staging user. Staging continues to require Apache Basic
  authentication for Modern and administrative endpoints. Classic is public;
  job/artifact access still requires its session capability in either presentation.
- Application and result documents prohibit dynamic evaluation. Only the results page with a verified viewer map may embed the same-origin renderer route. The iframe and its response CSP both use `sandbox allow-scripts` without `allow-same-origin`. The renderer route opens no PHP session.
- The Mol* bundle requires dynamic evaluation. The opaque frame allows evaluation and limits script loading to the two exact SHA-384 sources. Browser SRI verifies both scripts. The renderer uses nonce-scoped CSS, and its CSP permits only local Blob reads for model data. The two public scripts always use anonymous CORS and content-addressed URLs, including from the protected Modern view. They require no cached Basic credentials or third-party cookies. All application/job routes remain without CORS grants. The frame receives no credential through JavaScript or messaging and cannot read session cookies. Do not add the renderer's policy to the parent document or extend its asset-only CORS policy to protected data.
- The authenticated parent retrieves the frame from its own result scope and verifies its full SHA-256 before posting bytes. The renderer receives no URL, cookie, path, capability or server credentials. It accepts only a browser-delivered message from its actual parent and the exact serving origin, with one transferred reply port. The renderer rejects unknown fields, invalid or replayed request identities, overlapping requests, data over 10,000,000 bytes, absent atom IDs and overlapping color sets. It rehashes the bytes, pins successful frame IDs to their digests and verifies the complete loaded atom set plus all rendered highlight serials.
- The `dreamm-molecule/2` protocol binds each renderer boot to a fresh 128-bit nonce and each render to a fresh reply port. The parent accepts the ready message only from its actual opaque child, with the exact boot nonce and message keys. Render replies must match protocol, boot nonce, request nonce, sequence, frame ID and digest. Surface/reset switches are booleans; residue selections are bounded, ordered subsets of the verified atom inventory. Older completions cannot update the current view. The parent closes ports and the frame revokes each Blob URL. Loading/rendering failures offer a fresh renderer retry; only a WebGL initialization failure displays a projection of the same verified frame. A frame or mapping verification failure suppresses visualization and retains tables/exports.
- Table-to-viewer residue selection requires a unique match to the published chain, residue number/insertion and amino-acid identity. Missing or ambiguous identities receive no inferred selection. The authorized analysis-documentation download follows the same successful-publication and session-capability checks as results; it reveals no private paths or credentials and does not change scientific artifacts.
- For deployments and upgrades, verify this behavior through HTTPS, Apache and the dedicated FPM pool with SELinux enforcing. Keep the immutable artifact root read-only to PHP, protect publication paths and stage-only assets, and keep the session directory private to the pool UID. Test authenticated and cross-session delivery against a real coordinator publication. The local AF_UNIX test uses a fake peer and does not establish Rocky worker admission or deployment security.

- Original filenames are optional, bounded UTF-8 display metadata in the private
  queue specification, never executable arguments or storage paths. Status and
  recovery expose them only to the authorized job session; output is escaped.
- Approved manual/video and compound-reference resources allow inline GET/HEAD and single byte ranges
  after the same complete file-integrity check. Other result downloads retain
  attachment delivery and session authorization. Main CSP adds only same-origin
  media; the opaque molecular renderer and its message protocol are unchanged.
- `/admin/jobs` and `/admin/system` require existing Apache Basic authentication
  and PHP's trusted `REMOTE_USER`. They accept GET reports only. Fixed socket
  operations return bounded administration data, without queue capabilities,
  private paths, raw logs or arbitrary file/command access. PHP gains no database
  permissions or privileged execution. Administration pages start no session or
  analytics cookie. IP-based analytics are disabled; anonymous long-term rollups
  contain no job IDs, filenames, IPs, structures or access tokens.
- Retained IDs link to the same Classic status/results templates under
  `/admin/jobs/<id>`. Every status, structure, viewer-map and download request
  retains Apache administration authentication and the PHP `REMOTE_USER` guard.
  The private socket's fixed `admin_status` operation returns no job capabilities;
  no user-session grant is created and no recovery key is rendered. Ordinary
  `/jobs/<id>` routes still require the user's capability, including after an
  admin visit. Expired/deleted jobs remain unavailable to administrators.
