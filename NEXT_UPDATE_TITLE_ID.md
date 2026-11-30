# Pending: next regular update

Do not implement, build, deploy or release this migration separately now. Include it in the next normal update before publishing.

- Current shared ID(s): `VTPS20000`
- Proposed new ID(s): `VPSX00001` (verify uniqueness and Vita nine-character format before use).
- Data separation: Separate ux0:data/VitaPS2/ storage; preserve games, BIOS, saves and save states.

## Checklist
- [ ] Audit all production and experimental package IDs, packaging definitions, hardcoded runtime paths, update checks and workflows.
- [ ] Use independent unique IDs for production and laboratory packages.
- [ ] Isolate storage, logs, caches and credentials; keep upstream data intact. Offer explicit optional migration of non-sensitive data; require reauthentication where necessary.
- [ ] Explain in README and release notes that the new ID installs a separate bubble and existing users may need to install the new VPK manually.
- [ ] Validate the final VPK param.sfo in CI and test coexistence with upstream on physical Vita hardware.
- [ ] Preserve upstream credits and licenses.
- [ ] Build and test only as part of the next regular update.
