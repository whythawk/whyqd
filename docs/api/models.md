# Models

Every definition is a [Pydantic](https://docs.pydantic.dev/) model, as `whyqd.models`. A definition's `get` returns one, and its `set` accepts one, or a dictionary with the same keys. Each field's description is also in the [JSON Schemas](../ns/index.md#files).

## Schemas and fields

::: whyqd.models.SchemaModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.FieldModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ConstraintsModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.CategoryModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.PolicyModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.RulesModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.NumberFormatModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

## Data sources

::: whyqd.models.DataSourceModel
    options:
      show_root_heading: true
      heading_level: 3
      members:
        - get_checksum

::: whyqd.models.DialectModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ColumnModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ProfileModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.DataStructureModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.SpanModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.LettersModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ShownModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ShownRowModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.DataSourceAttributeModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

## Term lists and correspondences

::: whyqd.models.TermListModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.TermModel
    options:
      show_root_heading: true
      heading_level: 3
      members:
        - identifier

::: whyqd.models.OriginModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.CorrespondenceModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.MappingModel
    options:
      show_root_heading: true
      heading_level: 3
      members:
        - subject
        - target

## Crosswalks and transforms

::: whyqd.models.CrosswalkModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ActionScriptModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ReasonModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.TransformModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.PreviewModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.PreviewActionModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

## Reports

::: whyqd.models.ReportModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.CrosswalkReportModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.FindingModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ProposalModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.SettingModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

## Shared by definitions

::: whyqd.models.CitationModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.VersionModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ChecksumModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ReferenceModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ExtensionModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.UsedExtensionModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

## The catalogue of actions, and parsed scripts

::: whyqd.models.CatalogueModel
    options:
      show_root_heading: true
      heading_level: 3
      members:
        - get

::: whyqd.models.ActionEntryModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.SchemaActionModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.CategoryActionModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.MorphActionModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.SchemaScriptModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.CategoryScriptModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.MorphScriptModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.CategoryTermsModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false

::: whyqd.models.ModifierModel
    options:
      show_root_heading: true
      heading_level: 3
      members: false
