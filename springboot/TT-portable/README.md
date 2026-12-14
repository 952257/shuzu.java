# TT 小区物业系统 · 可移植压缩包

## 打包（生成「一个」zip）

```bash
cd springboot/TT-portable
chmod +x pack.sh
./pack.sh
```

只会生成 **一个** 压缩包（后端、前端、Windows 脚本全在里面）：

```
springboot/TT-物业系统-portable.zip
```

打包时如果设置了环境变量 `TT_SQL_DUMP`（指向 mysqldump 出来的 sql），会一并放进 `db/TT.sql`。脚本结束时会把同一个 zip 复制到桌面：`~/Desktop/TT物业系统-完整移植包.zip`。

包内结构：

```
TT-portable/
├── 使用说明.txt
├── START-HERE.txt
├── README.md
├── VERSION.txt
├── backend/          # Spring Boot 后端（springboot-TT）
├── frontend/         # Vue 前端（springboot-TT-web）
├── db/TT.sql         # 打包时导出的 TT 全库（有则包含）
├── config/           # env.sh / env.ps1
├── mac/              # setup.sh start.sh stop.sh
├── tools/            # Windows setup 时可下载的便携 JDK/Maven/Node
└── windows/
    ├── check.ps1
    ├── setup.ps1     # -ImportDb 导入全库，-InitSchema 只建演示库
    ├── start.ps1
    └── stop.ps1
```

`node_modules` 和 Maven `target` 不打进包，换电脑后由 setup 重新安装。

## macOS 使用

```bash
cd mac
chmod +x *.sh
./setup.sh --import-db
./start.sh
```

## Windows 使用

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup.ps1 -ImportDb
.\start.ps1
```

打开 http://localhost:5173 ，账号 `admin` / `admin`。

只要空演示库、不导入备份：Mac `./setup.sh`，Windows `.\setup.ps1 -InitSchema`（会 DROP 表，慎用）。
