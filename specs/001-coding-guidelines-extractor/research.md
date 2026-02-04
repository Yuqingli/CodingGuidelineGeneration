# Research Notes: RgManager Codebase Exploration

**Date**: 2026-02-03

## Codebase Overview

- **Location**: `Q:\src\Prelude\RgManager`
- **Repo**: `msdata.visualstudio.com/Database Systems/_git/RgManager`
- **Build system**: CMake + vcpkg
- **Source files**: ~6077 C++ files (.cpp, .h, .hpp)
- **Components**: rgagent, rgclient, rgserver, systemagents, test, util
- **Recent activity**: ~178 commits to main in past 12 months

## Observed Patterns

### Directory Structure
Each component follows a consistent pattern:
```
component/
├── api/          # Public headers (interfaces)
├── src/          # Implementation files
│   ├── linux/    # Platform-specific (Linux)
│   └── win/      # Platform-specific (Windows)
├── mock/         # Mock implementations for testing
└── unittest/     # Unit tests (GTest)
```

### Naming Conventions
- **Files**: `snake_case.cpp`, `snake_case.h`
- **Classes**: Likely `PascalCase` (seen in code: `ActiveReactors`, `TestReactor`, `IReactor`)
- **Interfaces**: `I` prefix (e.g., `IReactor`, `IRequestCoordinator`)
- **Namespaces**: `rg::host_client` (lowercase with `::`)
- **Member variables**: trailing underscore (`owner_`, `is_completed_`)
- **Test files**: `*_unittest.cpp`

### Testing
- **Framework**: Google Test (GTest)
- **Location**: `unittest/` directories colocated with source
- **Integration tests**: Separate `test/integration_tests/` directory
- **Mocks**: Dedicated `mock/` directories with mock headers

### Build
- CMake with `project_directory()` helper
- vcpkg for dependency management (`vcpkg.json`, `vcpkg-configuration.json`)
- Platform-specific code in `linux/` and `win/` subdirectories

### Existing Documentation
- `PR-Quality-Checklist.md` — references C++ Core Guidelines and FoundationTools CppGuidelines.md
- `docs/adr/` — 2 ADRs (merge instance, rgagent scale)
- `docs/rfcs/` — 3 RFCs (GC orphaned resources, rg_agent_service, system component migration)
- `docs/tsg/` — troubleshooting guides

### Key Observations for Tool Design
1. The `out/` and `build/` directories must be excluded from analysis
2. `dummy_cpp_files/` are auto-generated and should be excluded
3. Platform-specific code (`linux/`, `win/`) should be analyzed but flagged as platform-conditional
4. The `api/src/mock/unittest` structure is a strong convention worth extracting
5. GTest is the universal test framework — no competing test frameworks found
