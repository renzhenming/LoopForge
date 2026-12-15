# C++ 数据类 Pimpl

**铁律：** 新增/重构业务数据类（DTO、配置、模型等）一律 Pimpl；头文件不暴露数据成员，字段在 `struct Data` 中，经 `m_data` 访问。

1. 使用 `Base/BasicTemplate/include/BasicTemplate/PimplDataTemplate.h`：`PIMPL_SHARED_DATA_TEMPLATE`（默认，可拷贝）或 `PIMPL_UNIQUE_DATA_TEMPLATE`（独占、可移动）。勿手写裸指针样板。
2. 头文件：`class Xxx final { PIMPL_SHARED_DATA_TEMPLATE(Xxx, UNDECLARE) public: ... };` 自定义构造时用 `UNDECLARE` 关闭宏默认构造，在 cpp 定义 `struct Xxx::Data { ... }` 与 `m_data = std::make_shared<Data>()`。
3. getter/setter 只经 `m_data->`；字段仅出现在 cpp 的 `Data` 中。
4. 无状态工具类不必 Pimpl；需要独占不可拷贝时用 UNIQUE 宏。