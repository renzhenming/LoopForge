# C++ 类最小暴露

**铁律：** 成员默认 private；每个 public 接口能说清外部调用方，不暴露实现细节或调试接口。

1. public 仅构造/析构、必要 getter/setter 与行为；其余 private（派生需用再 protected 并说明）。
2. 仅测试用的构造/方法声明 private，测试通过 `friend class XxxTest` 或统一 `XxxTestAccessor` 访问；生产代码不引用友元。
3. 友元范围最小，禁止 friend 整个命名空间。
4. moc/序列化等框架强制公开时保持最小范围并在说明中写明原因。