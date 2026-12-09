# 盐雾台封存库

采集班次先接收八个不同测位的录波，封存后可补采。质检按测位范围开点，顺读设备接收整理好的原封存段。补采属于查询视图，顺读交付仍是该班的八块封存原样。

## 使用

`from saltstore import Archive`。`Archive.create(path)` 创建单盘文件，`Archive(path)` 打开同一个盘。两者都支持 `with`。调用方关闭库前应结束其启动的工作。

- `commit([(station, nbytes, pieces), ...])` 返回本区实际确认的批号。测位名为大写字母开头，随后可用大写字母、数字、短横线或下划线，最多 24 字符。`pieces` 是逐段产生字节的迭代对象，每段至多 64 KiB。长度以字节计，支持偶数长度。初次采集每件为 4 MiB，供料次序不限。封存后，补采区可收包括空样在内的批。参数、容量或供料不符时抛出 `ArchiveError` 的子类。
- `seal()` 在八个不同测位都确认后结束初次采集。补采区可存 4 MiB，写入批与查读均兼容原入口。补采同测位时，新开的质检读点见后值。
- `snapshot(first=None, last=None)` 打开范围读点。端点含在范围内，`None` 表示无边界。迭代产生 `(event, raw)`。`type=part` 带 `station` 和从该块起算的 `offset`，`raw` 是原字节，每次至多 64 KiB。每块末尾 `type=result` 带 `station`、`samples` 和 `span`，此时 `raw` 为空。空范围不产生事件。零长度样的样点数是零且 `span` 为 `None`。
- `compact()` 整理已封存段。`deliver()` 以相同事件形式交付顺读设备，未具备交付资格时抛 `NotReady`。顺读区是从文件偏移零开始的连续八个 4 MiB 槽。设备不经过质检范围入口。

同一盘文件的逻辑长度是 40 MiB 加 256 KiB，包含封存区、补采区、备用槽与控制区。运行的是进程强停场景。运维夹具可为 `Archive` 注入与 `os.pwrite` 同签名的写观测器，记录实际写入并暂停；顺读和冷开均检查实际盘面。

## 班次演练

从仓库根目录运行 `python3 -B incident.py --case all`。夹具以 B、C、A、D、E、F、G、H 供料，旧读点在 B 读到半块后暂停。整理中的实盘写入被扣住时，另一笔 Y、Z 补采占满补采区。演练输出实际字节摘要、样点数、峰峰值和分配峰值。另两轮分别在一次整理写入只落下前缀和该次写入完整落下时强停库进程，再开原文件复核并接做整理。可用 `--case paused-cycle`、`--case torn-cycle` 或 `--case written-cycle` 单独复演。业务不符时返回非零，夹具出错时报告执行异常。

`.pointwise-runtime.json` 登记本项目的运行方式，`verify` 运行原业务回归和班次演练，`demo` 直接演示班次。原业务回归可用 `python3 -B -m unittest -v test_archive` 单独运行。
