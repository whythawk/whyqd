# Models

Every definition is a [Pydantic](https://docs.pydantic.dev/) model, as `whyqd.models`. A definition's `get` returns one, and its `set` accepts one, or a dictionary with the same keys. Each field's description is also in the [JSON Schemas](../../ns/index.md#files).

| Page | Models |
|---|---|
| [Schemas and fields](schemas.md) | `SchemaModel`, `FieldModel`, `ConstraintsModel`, `CategoryModel`, `PolicyModel`, `RulesModel`, `NumberFormatModel` |
| [Data sources](datasources.md) | `DataSourceModel`, `DialectModel`, `ColumnModel`, `ProfileModel`, `DataStructureModel`, `SpanModel`, `LettersModel`, `ShownModel`, `ShownRowModel`, `DataSourceAttributeModel` |
| [Term lists and correspondences](termlists.md) | `TermListModel`, `TermModel`, `OriginModel`, `CorrespondenceModel`, `MappingModel` |
| [Crosswalks and transforms](crosswalks.md) | `CrosswalkModel`, `ActionScriptModel`, `ReasonModel`, `TransformModel`, `PreviewModel`, `PreviewActionModel` |
| [Reports](reports.md) | `ReportModel`, `CrosswalkReportModel`, `FindingModel`, `ProposalModel`, `SettingModel` |
| [Shared by definitions](shared.md) | `CitationModel`, `VersionModel`, `ChecksumModel`, `ReferenceModel`, `ExtensionModel`, `UsedExtensionModel` |
| [The catalogue of actions, and parsed scripts](catalogue.md) | `CatalogueModel`, `ActionEntryModel`, `SchemaActionModel`, `CategoryActionModel`, `MorphActionModel`, `SchemaScriptModel`, `CategoryScriptModel`, `MorphScriptModel`, `CategoryTermsModel`, `ModifierModel` |
