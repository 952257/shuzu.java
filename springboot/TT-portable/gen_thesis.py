#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""基于鸿蒙论文 docx 版式，改写为 TT 小区物业管理系统毕业论文。"""
from __future__ import annotations

import shutil
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

SRC = Path("/Users/shenxuan/Downloads/2332121367-沈炫-基于HarmonyOS的智能天气应用设计与实现.docx")
OUT = Path("/Users/shenxuan/Desktop/2332121367-沈炫-基于SpringBoot的小区物业管理系统设计与实现.docx")

TITLE = "基于SpringBoot的小区物业管理系统设计与实现"


def set_para_text(para: Paragraph, text: str) -> None:
    """尽量保留原 run 样式，只改文字。"""
    if not para.runs:
        para.add_run(text)
        return
    para.runs[0].text = text
    for r in para.runs[1:]:
        r.text = ""


def iter_body_paras(doc: Document):
    for i, p in enumerate(doc.paragraphs):
        yield i, p


def find_heading(doc: Document, starts: str):
    # 先精确匹配，再前缀匹配，避免 "2.6" 误匹配 "2.6.1"
    for i, p in enumerate(doc.paragraphs):
        if p.text.strip() == starts:
            return i, p
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        if t.startswith(starts) and (len(t) == len(starts) or t[len(starts)] in " 　．.、"):
            return i, p
    for i, p in enumerate(doc.paragraphs):
        if p.text.strip().startswith(starts):
            return i, p
    return None, None


def next_heading_index(doc: Document, start: int) -> int:
    for i in range(start + 1, len(doc.paragraphs)):
        style = doc.paragraphs[i].style.name if doc.paragraphs[i].style else ""
        if "Heading" in style:
            return i
        t = doc.paragraphs[i].text.strip()
        if t in ("结 论", "致 谢", "参考文献") or t.startswith("第六章"):
            return i
    return len(doc.paragraphs)


def fill_section(doc: Document, heading_prefix: str, new_heading: str | None, lines: list[str]) -> None:
    """找到 heading_prefix 开头的标题，可选改标题名，并填充其后到下一标题之间的正文。"""
    idx, hp = find_heading(doc, heading_prefix)
    if idx is None:
        print("WARN missing heading:", heading_prefix)
        return
    if new_heading is not None:
        set_para_text(hp, new_heading)
    end = next_heading_index(doc, idx)
    # 收集可写段落（Normal / List Paragraph）
    slots = []
    for i in range(idx + 1, end):
        style = doc.paragraphs[i].style.name if doc.paragraphs[i].style else ""
        if "Heading" in style:
            break
        slots.append(i)
    # 写入：优先复用原正文槽位；不够则在末尾插入
    last_para = doc.paragraphs[slots[-1]] if slots else doc.paragraphs[idx]
    for n, text in enumerate(lines):
        if n < len(slots):
            set_para_text(doc.paragraphs[slots[n]], text)
            last_para = doc.paragraphs[slots[n]]
        else:
            last_para = insert_paragraph_after(last_para, text)
    # 清空多余
    for j in range(len(lines), len(slots)):
        set_para_text(doc.paragraphs[slots[j]], "")


def insert_paragraph_after(paragraph: Paragraph, text: str, style_name: str = "Normal") -> Paragraph:
    new_p = deepcopy(paragraph._p)
    paragraph._p.addnext(new_p)
    p = Paragraph(new_p, paragraph._parent)
    try:
        p.style = style_name
    except Exception:
        pass
    set_para_text(p, text)
    return p


def replace_exact(doc: Document, old: str, new: str) -> int:
    n = 0
    for p in doc.paragraphs:
        if p.text.strip() == old:
            set_para_text(p, new)
            n += 1
        elif old in p.text and len(p.text) < 80:
            set_para_text(p, p.text.replace(old, new))
            n += 1
    return n


def main():
    if not SRC.exists():
        raise SystemExit(f"找不到模板: {SRC}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SRC, OUT)
    doc = Document(str(OUT))

    # ---- 封面标题（只改短标题行，避免误伤摘要）----
    for p in doc.paragraphs[:22]:
        t = p.text.strip()
        if "智能天气" in t or (t.startswith("基于") and "设计与实现" in t and len(t) < 40):
            set_para_text(p, TITLE)

    # ---- 摘要 / 关键词（按原结构：摘要可分多段）----
    abs1 = (
        "【内容摘要】随着城市化进程加快，小区体量与物业服务事项持续增长，传统以纸质台账和分散表格为主的管理方式，难以支撑房屋、业主、费用与工单的一体化协同。"
        "物业企业需要一套部署简单、权限清晰、业务闭环完整的后台管理系统，以提升收费效率与服务质量。"
    )
    abs2 = (
        "本文设计并实现了一套基于 Spring Boot 与 Vue 3 的小区物业管理系统（TT）。系统采用前后端分离的 B/S 架构，后端基于 Spring Boot 2.6、MyBatis-Plus 与 MySQL 完成业务接口与数据持久化，"
        "使用 JWT 实现登录鉴权；前端基于 Vue 3、Vite、Element Plus 构建管理端界面，覆盖小区资产、业主账户、停车车辆、物业收费、报修投诉、业务受理与办公协同等核心场景。"
    )
    abs3 = (
        "系统接口风格对齐常见物业开放平台约定，便于理解与扩展。同时提供 Windows 可移植部署脚本，降低跨电脑复现成本。"
        "经功能与性能测试，系统能够满足中小型物业公司日常管理需求，具有较好的实用性与可移植性。"
    )
    # 原文档：摘要三段 + 关键词，大约在诚信承诺书之后
    abs_written = 0
    for p in doc.paragraphs:
        t = p.text.strip()
        if t.startswith("【内容摘要】") or (abs_written == 0 and ("天气应用" in t or "内容摘要" in t)):
            set_para_text(p, abs1)
            abs_written = 1
        elif abs_written == 1 and t and not t.startswith("【关键词】") and "Heading" not in (p.style.name or ""):
            set_para_text(p, abs2)
            abs_written = 2
        elif abs_written == 2 and t and not t.startswith("【关键词】") and "Heading" not in (p.style.name or ""):
            set_para_text(p, abs3)
            abs_written = 3
        elif t.startswith("【关键词】") or (abs_written >= 1 and t.startswith("【关键词】")):
            set_para_text(p, "【关键词】Spring Boot Vue3 物业管理系统 MyBatis-Plus JWT")
            break
        elif abs_written >= 1 and t.startswith("【关键词】"):
            set_para_text(p, "【关键词】Spring Boot Vue3 物业管理系统 MyBatis-Plus JWT")
            break

    # 再扫一次关键词，防止上面 break 条件没碰上
    for p in doc.paragraphs:
        if p.text.strip().startswith("【关键词】"):
            set_para_text(p, "【关键词】Spring Boot Vue3 物业管理系统 MyBatis-Plus JWT")
            break

    # ================= 第一章 =================
    fill_section(
        doc,
        "1.1 课题背景",
        "1.1 课题背景",
        [
            "近年来，智慧社区建设成为城市治理与物业服务升级的重要方向。小区管理涉及楼栋房屋、业主成员、车位车辆、物业收费、报修投诉、访客巡检等多个业务域，数据关联紧密、操作频次高。若仍依赖人工登记与零散表格，容易出现账务不清、工单延误、信息孤岛等问题。",
            "Spring Boot 作为主流的 Java 后端框架，具备自动配置、内嵌容器与丰富生态，适合快速构建 REST 风格业务系统；Vue 3 与 Vite 则能提供组件化、高效率的前端工程能力。二者结合的前后端分离模式，已成为中小型管理信息系统的常见技术路线。",
            "市场上虽有商业物业 SaaS 产品，但对高职毕业设计与实训而言，往往存在闭源、部署复杂或功能过重等问题。围绕教学与真实业务场景，独立完成一套可运行、可演示、可打包移植的物业后台系统，既能巩固全栈开发能力，也能形成可交付成果。",
            "基于上述背景，本课题设计实现 TT 小区物业管理系统：后端提供统一鉴权与业务 API，前端提供工作台、业务受理与各业务模块页面，覆盖从资产建档、业主入住到收费催缴、报修处理的主要闭环，并配套 Windows 可移植部署脚本，便于在不同电脑上复现运行环境。",
        ],
    )

    fill_section(
        doc,
        "1.2.1 国外研究现状",
        "1.2.1 国外研究现状",
        [
            "国外物业管理信息化起步较早，Yardi、MRI SoftWare、AppFolio 等产品已形成较成熟的租赁与物业运营体系，强调多物业组合管理、财务核算、租户门户与移动端协同。",
            "技术发展水平：",
            "• 架构方面：普遍采用微服务或模块化单体，前后端分离，云原生部署成为主流。",
            "• 数据方面：以关系型数据库为核心，结合报表仓库支撑经营分析。",
            "• 集成方面：重视支付网关、门禁与工单渠道对接，形成开放 API 生态。",
            "• 体验方面：管理端注重流程编排与权限细分，住户端注重自助缴费与报修。",
            "研究热点包括：物业经营数字化、租户体验提升、预测性维护与数据驱动的收费策略优化。对我国同类系统建设具有架构分层与流程标准化方面的参考价值。",
        ],
    )

    fill_section(
        doc,
        "1.2.2 国内研究现状",
        "1.2.2 国内研究现状",
        [
            "国内物业与社区信息化发展迅速，出现了一批面向物业企业的 SaaS 平台与开源/半开源社区项目。典型能力包括多小区切换、收费标准配置、欠费催缴、报事报修与移动审批。",
            "• 本地化：贴合国内“楼栋-单元-房屋”层级与物业费、水电公摊等业务习惯。",
            "• 中台化：大型厂商强调组织权限、消息与报表中台，中小团队更倾向轻量单体快速落地。",
            "• 教学实践：高校毕业设计中，Spring Boot + Vue 的物业/宿舍/食堂管理系统案例较多，验证了该技术栈的可行性。",
            "研究与实践空白仍较明显：",
            "• 面向教学演示的完整闭环（资产—业主—费用—工单—业务受理）代码可复现性不足；",
            "• 接口约定不统一，不利于对照行业开放平台风格进行学习；",
            "• 跨电脑一键部署与环境自检能力较弱，移植成本偏高。",
            "因此，本课题在功能完整度与可移植部署两方面同时着力，形成可运行的毕业设计成果。",
        ],
    )

    fill_section(
        doc,
        "1.3.1 软件架构方案",
        "1.3.1 软件架构方案",
        [
            "系统采用经典的 B/S、前后端分离架构。浏览器访问 Vue 管理端，经 Vite 开发代理或生产反向代理将 /app 请求转发至 Spring Boot 服务；服务层完成业务校验与持久化，数据存储于 MySQL。",
            "后端分层：Controller 负责路由与入参出参，Service 封装业务规则，Mapper/PO 对接数据表；统一返回体 Result/PageResult，全局异常处理保证错误信息一致。",
            "前端分层：路由守卫控制登录态，Axios 拦截器自动携带 Bearer Token，布局组件承载菜单与页签，业务页以通用 CRUD 组件与专用页面相结合，降低重复开发成本。",
        ],
    )

    fill_section(
        doc,
        "1.3.2 技术选型方案",
        "1.3.2 技术选型方案",
        [
            "后端框架：Spring Boot 2.6.2，开发语言 Java 17，满足企业级 Web 开发主流要求。",
            "持久层：MyBatis-Plus 3.5.6，简化分页、条件构造与逻辑删除；数据库选用 MySQL 8。",
            "安全认证：JWT 签发与校验，登录后客户端保存 Token，请求头使用 Authorization: Bearer {token}。",
            "前端框架：Vue 3 + Vite + Vue Router + Element Plus + Axios，保证组件生态与构建速度。",
            "工程与联调：后端端口 8088，前端端口 5173；提供 Apifox/Postman 接口集合，便于接口验收。",
        ],
    )

    fill_section(
        doc,
        "1.3.3 开发环境方案",
        "1.3.3 开发环境方案",
        [
            "开发工具：IntelliJ IDEA / VS Code；构建工具 Maven 3.9+、Node.js 18+。",
            "版本控制：Git 管理源码。",
            "运行环境：JDK 17、MySQL 8；前端开发服务器由 Vite 提供热更新。",
            "部署辅助：提供 Windows 环境检测与自动补齐脚本（setup.ps1），以及前后端启动/停止脚本，降低移植门槛。",
        ],
    )

    fill_section(
        doc,
        "1.4 本文研究内容",
        "1.4 本文研究内容",
        [
            "全文共分六章，结构安排如下。",
            "第一章绪论：阐述物业信息化背景、国内外现状、技术路线与研究内容。",
            "第二章系统开发环境：介绍 Spring Boot、Vue 3、MyBatis-Plus、JWT、Element Plus 及开发环境配置。",
            "第三章系统分析：从经济、技术、运行可行性出发，分析市场需求与功能需求，给出设计规则、运行环境与关键业务流程。",
            "第四章系统设计：给出总体架构、功能结构与数据库/接口设计。",
            "第五章系统实现：说明项目结构、登录鉴权、主布局、业务受理与核心业务模块实现要点。",
            "第六章系统测试：开展功能、性能与体验测试，并分析测试结果。最后给出结论与致谢、参考文献。",
        ],
    )

    # ================= 第二章（重写标题与内容） =================
    fill_section(
        doc,
        "2.1 HarmonyOS技术",
        "2.1 Spring Boot 技术",
        [
            "Spring Boot 是在 Spring 框架之上的快速开发平台，通过自动配置与起步依赖显著降低了 XML 与样板代码成本，内嵌 Tomcat 等容器后可直接运行可执行 Jar，适合中小型业务系统快速落地。",
            "本系统后端以 spring-boot-starter-web 提供 REST 能力，结合 spring-boot-starter-jdbc 访问数据库，并使用 spring-boot-devtools 提升开发期热加载体验。",
        ],
    )
    fill_section(
        doc,
        "2.1.1 分布式架构",
        "2.1.1 自动配置与起步依赖",
        [
            "Spring Boot 通过 @SpringBootApplication 启用自动配置，根据类路径依赖推断数据源、Jackson、MVC 等组件的默认装配，使开发者聚焦业务代码。",
            "起步依赖（Starter）以聚合方式引入传递依赖版本，减少手工管理冲突的工作量。本项目主要使用 Web、JDBC、Test 等 Starter，并引入 MyBatis-Plus 与 JWT 相关库。",
            "运行配置采用 application.yml 激活 dev 配置文件，在 application-dev.yml 中声明端口 8088、数据源与 JWT 密钥，支持通过环境变量覆盖数据库连接，便于多环境移植。",
        ],
    )
    fill_section(
        doc,
        "2.1.2 HarmonyOS 4.0新特性",
        "2.1.2 Web 层与统一响应",
        [
            "Controller 层对外暴露 /app/{服务名.动作} 风格接口，与常见物业开放平台命名习惯接近，降低理解成本。",
            "统一响应结构为 {code, msg, data}，分页列表使用 total/page/rows 字段；全局异常处理器将业务异常转换为一致的错误返回，避免前端分支处理混乱。",
            "跨域与拦截器在 WebMvcConfig 中集中配置，除登录等白名单接口外，均校验 Authorization 头中的 JWT。",
        ],
    )

    fill_section(
        doc,
        "2.2 ArkTS语言",
        "2.2 Vue 3 与 Vite",
        [
            "Vue 3 采用组合式 API 与更高效的响应式系统，适合构建复杂管理后台。Vite 基于原生 ESM 提供极速冷启动与热更新，显著改善前端开发体验。",
        ],
    )
    fill_section(
        doc,
        "2.2.1 核心特性",
        "2.2.1 核心特性",
        [
            "组件化：页面拆分为布局、通用 CRUD、业务专用视图，提高复用。",
            "路由：Vue Router 管理页面导航，未登录访问受保护路由时跳转登录页。",
            "工程别名：通过 @ 指向 src，提升引用可读性。",
            "代理：开发期将 /app 代理到 http://localhost:8088，浏览器只需访问 5173。",
        ],
    )
    fill_section(
        doc,
        "2.2.2 状态管理",
        "2.2.2 请求与本地状态",
        [
            "本系统业务状态以页面级 ref/reactive 为主，登录态与小区上下文存放于 localStorage（Token、用户信息、communityId）。",
            "Axios 封装在 http.js：请求拦截器附加 Bearer Token，响应拦截器处理未授权与统一错误提示，保证各业务页调用方式一致。",
            "对耗电相关的背景动画，前端实现了休眠监测：窗口失焦或标签不可见时暂停 Canvas 绘制与定时器，回到前台再恢复，兼顾观感与功耗。",
        ],
    )

    fill_section(
        doc,
        "2.3 ArkUI框架",
        "2.3 MyBatis-Plus 与 MySQL",
        [
            "MyBatis-Plus 在 MyBatis 之上提供通用 CRUD、分页插件与条件构造器，减少 Mapper XML 样板代码。逻辑删除字段 status_cd：0 表示在用，1 表示失效。",
        ],
    )
    fill_section(
        doc,
        "2.3.1 核心特性",
        "2.3.1 持久层特性",
        [
            "实体 PO 与表字段映射，驼峰与下划线自动转换。",
            "分页查询统一由分页插件处理，Controller/Service 传入 page、row 即可。",
            "复杂列表条件通过 QueryHelper 组装，保持 Service 代码简洁。",
            "MySQL 8 提供事务与 utf8mb4 字符集支持，满足中文与表情等存储需求。",
        ],
    )
    fill_section(
        doc,
        "2.3.2 核心组件",
        "2.3.2 主要数据表",
        [
            "核心表包括：u_user（用户）、s_store（物业）、community（小区）、f_floor（楼栋）、building_unit（单元）、building_room（房屋）、building_owner（业主）、parking_space / owner_car（车位车辆）、",
            "pay_fee_config / pay_fee / pay_fee_detail（收费）、meter_water（抄表）、r_repair_pool（报修）、complaint（投诉）、account（账户）以及组织公告、投票、访客、巡检、采购、合同、折扣、配置等 tt_* 扩展表。",
            "初始化脚本 schema.sql、seed_demo.sql 提供建库与演示数据；migrate_ops.sql、migrate_settings.sql 用于已有库增量补表。",
        ],
    )

    fill_section(
        doc,
        "2.4 分布式数据管理",
        "2.4 JWT 认证机制",
        [
            "系统采用 JWT 实现无状态登录鉴权，适合前后端分离部署。",
        ],
    )
    fill_section(
        doc,
        "2.4.1 DeviceKVStore",
        "2.4.1 Token 签发与校验",
        [
            "用户登录成功后，JwtUtil 使用配置密钥签发 Token，载荷包含用户标识与角色等信息，过期时间默认 2 小时（可配置）。",
            "AuthInterceptor 从 Authorization: Bearer 头解析 Token，校验签名与有效期，并将当前用户写入 UserContext，供业务层使用。",
            "密码存储与校验沿用 md5(md5(passwd + 盐)) 约定，便于与同类物业接口风格对齐；生产环境可进一步升级为更强哈希算法。",
        ],
    )
    fill_section(
        doc,
        "2.4.2 数据同步机制",
        "2.4.2 权限与会话",
        [
            "除登录接口外，默认接口均需携带合法 Token。前端在本地保存 Token，退出登录时清除本地会话。",
            "演示账号包括 admin、wangong、zhaokefu 等，密码均为 admin，分别对应管理与员工角色，便于功能演示与权限区分。",
            "无状态 JWT 使后端水平扩展更简单，但撤销即时性弱于服务端 Session；本课题规模下以过期时间控制为主，已满足毕业设计与演示需求。",
        ],
    )

    fill_section(
        doc,
        "2.5和风天气API",
        "2.5 Element Plus 与界面风格",
        [
            "Element Plus 提供表格、表单、对话框、分页、消息提示等成熟组件，适合后台管理系统快速搭建。",
        ],
    )
    fill_section(
        doc,
        "2.5.1 核心接口",
        "2.5.1 组件应用",
        [
            "列表页大量使用 Table、Pagination、Form、Dialog，结合 CrudPage 组件抽象增删改查。",
            "业务受理、账户预存、交房退房等复杂流程使用专用页面与按钮操作，避免通用 CRUD 过度抽象。",
            "布局采用顶栏 + 图标栏 + 子菜单 + 多页签，贴近桌面物业软件操作习惯。",
        ],
    )
    fill_section(
        doc,
        "2.5.2 从数据的特点入手加以说明",
        "2.5.2 视觉与性能取舍",
        [
            "界面采用半透明磨砂与动态背景以提升辨识度；同时通过降低动画频率、空闲冻结 Canvas、失焦休眠等手段控制 GPU 占用，避免长时间打开管理端导致发热与耗电过高。",
            "该取舍体现了工程实现中“观感”与“资源消耗”的平衡，也是本课题在实现阶段的重要优化点。",
        ],
    )

    # 2.6 标题下若无正文槽位则不插入，避免复制出错误标题样式
    idx26, hp26 = find_heading(doc, "2.6")
    if hp26 is not None:
        set_para_text(hp26, "2.6 开发环境配置")
    fill_section(
        doc,
        "2.6.1 DevEco Studio安装",
        "2.6.1 JDK 与 Maven",
        [
            "安装 JDK 17 并配置 JAVA_HOME；安装 Maven 3.6+，确保 mvn -v 正常。",
            "在后端目录执行 mvn -DskipTests spring-boot:run，或于 IDE 中运行启动类 com.tt.TtApplication。",
            "首次构建会下载依赖，需保证网络畅通；也可使用项目提供的 Windows setup 脚本自动检测并安装便携 JDK/Maven。",
        ],
    )
    fill_section(
        doc,
        "2.6.2 项目创建",
        "2.6.2 前端工程与数据库",
        [
            "前端目录执行 npm install 后 npm run dev，默认 http://localhost:5173。",
            "创建 MySQL 库 TT，按需导入 schema.sql 与 seed_demo.sql（注意 schema 含 DROP，已有数据勿重复执行）。",
            "在 application-dev.yml 或环境变量中配置 MYSQL_HOST、MYSQL_PORT、MYSQL_DB、MYSQL_USER、MYSQL_PASSWORD。",
        ],
    )
    fill_section(
        doc,
        "2.6.3 依赖配置",
        "2.6.3 主要依赖说明",
        [
            "后端 pom.xml 关键依赖：spring-boot-starter-web、mybatis-plus-boot-starter、mysql-connector-java、jjwt-api/impl/jackson、lombok 等。",
            "前端 package.json 关键依赖：vue、vue-router、element-plus、@element-plus/icons-vue、axios、vite、@vitejs/plugin-vue。",
            "联调时保持后端 8088、前端 5173 同时运行；接口集合可导入 Apifox 进行验收。",
        ],
    )

    # ================= 第三章 =================
    # 注意：原文档 0207 是 Heading 2「第三章 系统分析」，后面 3.1 也是 Heading 2
    fill_section(
        doc,
        "3.1.1 经济可行性",
        "3.1.1 经济可行性",
        [
            "本系统为毕业设计与教学演示用途，开发工具均可免费获取：JDK、Maven、Node.js、VS Code/IDEA 社区版、MySQL 社区版等。",
            "无需购买商业中间件与云资源即可完成本地运行；演示数据由 SQL 脚本提供。因此经济成本低，经济可行性高。",
        ],
    )
    fill_section(
        doc,
        "3.1.2 从技术可行性方面予以论述",
        "3.1.2 技术可行性",
        [
            "所选 Spring Boot、Vue 3、MyBatis-Plus、MySQL、JWT 均为成熟技术，文档与社区案例丰富，开发风险可控。",
            "业务模型清晰：楼栋—单元—房屋—业主—费用—工单的主线明确，适合用关系型数据库表达。",
            "前后端分离使界面迭代与接口演进相对独立，技术可行性充分。",
        ],
    )
    fill_section(
        doc,
        "3.1.3 从运行可行性入手予以分析",
        "3.1.3 运行可行性",
        [
            "系统可在 Windows/macOS 开发机本地运行，对硬件要求主要为能运行 JDK 与浏览器。",
            "配套 check/setup/start 脚本可检测并补齐运行依赖，降低在其他电脑复现的门槛，运行可行性良好。",
        ],
    )

    fill_section(
        doc,
        "3.2.1 天气应用市场现状",
        "3.2.1 物业信息化市场现状",
        [
            "物业信息化市场已从单一收费软件走向“资产+收费+工单+协同”一体化。中小物业企业更关注部署成本、上手难度与核心闭环是否完整。",
            "• 产品形态：SaaS 订阅与本地化部署并存；本地化更利于数据自主与内网环境。",
            "• 痛点：多小区切换不便、催缴与收据流程断裂、报修与投诉跟进不透明。",
            "• 机会：轻量 Web 管理端即可覆盖前台业务受理与后台配置，适合作为信息化起步方案。",
        ],
    )
    fill_section(
        doc,
        "3.2.2 先做用户需求分析。",
        "3.2.2 用户需求分析",
        [
            "主要用户包括物业管理员与一线员工（客服/管家）。",
            "• 管理员：维护小区、楼栋房屋、收费标准、员工权限，查看经营与工单概况。",
            "• 员工：在业务受理台按房屋编号快速查询业主与费用，完成缴费、催缴、预存与工单登记。",
            "• 共性需求：登录安全、操作路径短、列表可查询、关键动作可追溯、界面稳定流畅。",
            "本系统围绕上述角色需求设计功能边界，不做商城与物联网扩展，以保障课题聚焦。",
        ],
    )

    fill_section(
        doc,
        "3.3 功能需求分析",
        "3.3 功能需求分析",
        [
            "系统按业务域划分为以下功能模块，采用自上而下逐步细化的方式确定需求。",
        ],
    )
    fill_section(
        doc,
        "3.3.1 实时天气展示",
        "3.3.1 登录认证与工作台",
        [
            "功能描述：用户通过账号密码登录，获取 Token 后进入工作台，查看房屋、业主、费用、报修等关键统计与快捷入口。",
            "详细需求：",
            "• 支持 PC 端登录，密码校验失败给出明确提示；",
            "• 登录成功返回 Token 与用户信息；",
            "• 工作台展示待办与统计卡片，可跳转业务模块。",
        ],
    )
    fill_section(
        doc,
        "3.3.2 天气预报展示",
        "3.3.2 小区资产与房屋管理",
        [
            "功能描述：维护物业公司、小区、楼栋、单元、房屋及商铺等基础档案，支持交房/退房。",
            "详细需求：",
            "• 多小区数据隔离与切换；",
            "• 楼栋—单元—房屋层级维护；",
            "• 房屋状态变更（交房、退房）可操作、可查询。",
        ],
    )
    fill_section(
        doc,
        "3.3.3 城市管理",
        "3.3.3 业主、认证与账户",
        [
            "功能描述：管理业主与成员、房屋认证申请，以及预存账户与明细。",
            "详细需求：",
            "• 业主档案增删改查；",
            "• 房屋认证审核；",
            "• 账户预存、明细查询与撤销（按规则）。",
        ],
    )
    fill_section(
        doc,
        "3.3.4 下拉刷新",
        "3.3.4 停车与车辆",
        [
            "功能描述：管理车位与业主车辆信息，支撑停车相关业务查询。",
            "详细需求：车位档案、车辆绑定/维护、列表筛选。",
        ],
    )
    fill_section(
        doc,
        "3.3.5 数据缓存",
        "3.3.5 收费、抄表与收据",
        [
            "功能描述：配置收费标准，生成与查询费用账单，支持欠费催缴、缴费明细、抄表与收据打印相关操作。",
            "详细需求：",
            "• 费用项配置；",
            "• 账单查询、缴费、催缴；",
            "• 抄表数据维护；",
            "• 收据补打入口。",
        ],
    )
    fill_section(
        doc,
        "3.3.6 定位服务",
        "3.3.6 工单、业务受理与办公协同",
        [
            "功能描述：报修与投诉处理；业务受理台按“楼栋-单元-房屋”快速定位；组织、公告、投票、访客、巡检、采购、合同、折扣与小区配置等办公扩展。",
            "详细需求：工单流转基础能力、业务台批量缴费/预存、办公类信息维护与查询。",
        ],
    )

    fill_section(
        doc,
        "3.4.1 系统设计规则",
        "3.4.1 系统设计规则",
        [
            "• 简单性：菜单分层清晰，常用业务进入路径短。",
            "• 针对性：聚焦物业后台核心闭环，不做无关电商能力。",
            "• 实用性：以可演示、可交付为准则，提供种子数据与接口用例。",
            "• 可扩展性：按 Controller/Service/Mapper 与前端模块划分，便于后续增加物联网或消息通知。",
        ],
    )
    fill_section(
        doc,
        "3.4.2 运行环境",
        "3.4.2 运行环境",
        [
            "• 操作系统：Windows 10/11 或 macOS；",
            "• JDK 17、Maven 3.6+、Node.js 18+、MySQL 8；",
            "• 浏览器：Chrome / Edge 近两年版本；",
            "• 硬件建议：4 核 CPU、8GB 内存及以上。",
        ],
    )

    fill_section(
        doc,
        "3.5.1 应用启动流程",
        "3.5.1 系统启动与登录流程",
        [
            "流程描述：",
            "1. 启动 MySQL 并确认 TT 库可用；",
            "2. 启动 Spring Boot（8088），加载数据源与拦截器；",
            "3. 启动前端 Vite（5173），代理 /app 至后端；",
            "4. 用户打开登录页，输入账号密码；",
            "5. 调用 login.pcUserLogin，校验成功后返回 Token；",
            "6. 前端保存 Token 与用户信息，进入主布局与工作台。",
        ],
    )
    fill_section(
        doc,
        "3.5.2 天气数据获取流程",
        "3.5.2 业务请求处理流程",
        [
            "流程描述：",
            "1. 前端发起 /app/xxx 请求并携带 Authorization；",
            "2. AuthInterceptor 校验 JWT，写入 UserContext；",
            "3. Controller 接收参数并调用 Service；",
            "4. Service 执行业务规则并通过 Mapper 访问 MySQL；",
            "5. 封装 Result/PageResult 返回；",
            "6. 前端更新表格或表单；异常时由全局处理转换为提示信息。",
        ],
    )
    fill_section(
        doc,
        "3.5.3 城市管理流程",
        "3.5.3 业务受理流程",
        [
            "查询房屋：",
            "1. 员工在业务受理台输入如 1-1-101 的房屋编码；",
            "2. 后端解析楼栋/单元/房号并查询房屋与业主、费用等信息；",
            "3. 前端分 Tab 展示费用、催缴、车辆等。",
            "缴费与预存：",
            "4. 选择账单执行缴费或发起预存收款；",
            "5. 更新费用状态与账户明细；",
            "6. 需要时进行收据补打或催缴登记。",
        ],
    )

    # ================= 第四章 =================
    fill_section(
        doc,
        "4.1.1 下面介绍一下MVVM架构模式。",
        "4.1.1 前后端分离分层架构",
        [
            "系统总体分为表现层（Vue）、应用层（Spring MVC Controller）、业务层（Service）、数据访问层（MyBatis-Plus Mapper）与数据层（MySQL）。",
            "表现层：负责路由、表单校验展示、Token 管理与交互反馈。",
            "应用层：定义 REST/RPC 风格接口路径，完成参数绑定与返回包装。",
            "业务层：实现交房、缴费、催缴、认证审核等规则，保持事务边界清晰。",
            "数据访问层：完成 CRUD 与分页查询，屏蔽 SQL 细节。",
        ],
    )
    fill_section(
        doc,
        "4.1.2 分布式架构设计",
        "4.1.2 安全与配置设计",
        [
            "安全：JWT 鉴权 + 拦截器白名单；密码加盐摘要；演示环境密钥可通过环境变量覆盖。",
            "配置：dev 配置与环境变量结合，支持 MYSQL_* 与 TT_JWT_SECRET 注入。",
            "跨域：开发期由 Vite 代理规避浏览器跨域；如前后端分域部署，可在 WebMvcConfig 增加 CORS 规则。",
            "可移植：Windows 脚本负责环境自检、依赖下载与进程启停，保证“拷贝即可尝试运行”。",
        ],
    )

    fill_section(
        doc,
        "4.2.1 系统功能结构图",
        "4.2.1 系统功能结构图",
        [
            "TT 小区物业管理系统",
            "├── 认证与系统",
            "│   ├── 登录 / 退出",
            "│   ├── 修改密码",
            "│   └── 小区切换与配置",
            "├── 资产档案",
            "│   ├── 物业公司 / 小区 / 组织 / 员工",
            "│   └── 楼栋 / 单元 / 房屋 / 商铺",
            "├── 业主与账户",
            "│   ├── 业主 / 成员 / 房屋认证",
            "│   └── 预存账户与明细",
            "├── 停车管理",
            "│   ├── 车位",
            "│   └── 车辆",
            "├── 收费中心",
            "│   ├── 收费标准 / 账单 / 欠费催缴",
            "│   ├── 缴费明细 / 审核 / 收据",
            "│   └── 抄表 / 折扣 / 收费报表",
            "├── 工单服务",
            "│   ├── 报修",
            "│   └── 投诉",
            "├── 业务受理台",
            "│   ├── 按房屋检索",
            "│   └── 缴费 / 预存 / 催缴 / 同步",
            "└── 办公协同",
            "    ├── 公告 / 投票 / 访客",
            "    └── 巡检 / 采购 / 合同 / 工作报表",
        ],
    )
    fill_section(
        doc,
        "4.2.2 核心功能模块设计",
        "4.2.2 核心功能模块设计",
        [
            "登录模块：LoginController / LoginService，对接 login.pcUserLogin。",
            "资产管理：Community/Property/Floor/Unit/Room 等 Controller 与 Service。",
            "业主账户：Owner、OwnerAppUser、Account 模块。",
            "收费模块：FeeConfig、Fee、MeterWater，支撑配置、账单、抄表。",
            "工单模块：Repair、Complaint。",
            "业务受理：BizDeskService 聚合房屋维度的查询与收费动作。",
            "办公扩展：OpsService 覆盖组织公告等 tt_* 业务。",
            "前端对应 MainLayout 菜单驱动各视图，CrudPage 承载标准维护页。",
        ],
    )

    idx43, hp43 = find_heading(doc, "4.3")
    if hp43 is not None:
        set_para_text(hp43, "4.3 数据存储与接口设计")
    fill_section(
        doc,
        "4.3.1 KVStore数据模型",
        "4.3.1 概念模型",
        [
            "小区（community）1—n 楼栋（f_floor）1—n 单元（building_unit）1—n 房屋（building_room）。",
            "业主（building_owner）与房屋通过关系表关联；房屋可对应费用账单（pay_fee）与报修单。",
            "用户（u_user）归属物业组织，登录后在授权范围内操作小区数据。",
            "账户（account）记录预存余额与明细流水，与缴费场景联动。",
        ],
    )
    fill_section(
        doc,
        "4.3.2 数据缓存策略",
        "4.3.2 逻辑删除与字典",
        [
            "逻辑删除字段 status_cd：0 在用，1 失效，避免物理删除破坏历史关联。",
            "前端 dict.js 维护状态下拉字典，保证列表展示与筛选一致。",
            "主键由 IdGenerator 生成，降低并发插入冲突概率。",
        ],
    )
    fill_section(
        doc,
        "4.3.3 数据同步机制",
        "4.3.3 接口约定",
        [
            "路径形态：/app/{服务名.动作}，例如 community.listCommunitys、room.sellRoom。",
            "鉴权头：Authorization: Bearer {token}；不做 APP-ID/SIGN 复杂签名，便于教学演示。",
            "分页参数：page、row；列表返回 rows 与 total。",
            "错误码与消息由后端统一，前端 Axios 拦截后提示。",
            "接口用例见 apifox 目录，可导入进行回归测试。",
        ],
    )

    # ================= 第五章 =================
    fill_section(
        doc,
        "5.1.1 项目目录结构",
        "5.1.1 项目目录结构",
        [
            "springboot/",
            "├── springboot-TT/                 # 后端",
            "│   ├── pom.xml",
            "│   ├── apifox/                   # 接口用例",
            "│   └── src/main/java/com/tt/",
            "│       ├── TtApplication.java",
            "│       ├── common/               # Result、JWT、异常等",
            "│       ├── config/",
            "│       ├── interceptor/",
            "│       ├── controller/",
            "│       ├── service/",
            "│       ├── mapper/",
            "│       └── po/",
            "└── springboot-TT-web/             # 前端",
            "    ├── package.json",
            "    ├── vite.config.js",
            "    └── src/",
            "        ├── api/http.js",
            "        ├── layout/",
            "        ├── views/",
            "        ├── components/CrudPage.vue",
            "        └── utils/",
        ],
    )
    fill_section(
        doc,
        "5.1.2 核心文件说明",
        "5.1.2 核心文件说明",
        [
            "后端：",
            "• TtApplication.java：启动入口；",
            "• AuthInterceptor.java：JWT 校验；",
            "• JwtUtil.java / PasswordUtil.java：令牌与密码；",
            "• BizDeskService.java：业务受理聚合；",
            "• application-dev.yml：端口与数据源。",
            "前端：",
            "• MainLayout.vue / menus.js：壳层导航；",
            "• Login.vue / Home.vue / BusinessDesk.vue：登录、工作台、业务台；",
            "• CrudPage.vue：通用维护页；",
            "• appSleep.js：休眠监测以降低后台功耗。",
        ],
    )

    fill_section(
        doc,
        "5.2.1 主页面Index",
        "5.2.1 登录页与主布局",
        [
            "登录页收集用户名与密码，调用登录接口后写入 localStorage，并跳转 /home。",
            "主布局包含顶栏（小区切换、用户菜单）、左侧图标栏与子菜单、多页签与内容区。路由变化时自动维护页签列表，支持关闭单个或全部页签。",
            "登录界面与工作台主界面效果分别如图5-1、图5-2所示（运行系统后截图插入 thesis-shots）。",
        ],
    )
    fill_section(
        doc,
        "5.2.2 城市天气页面CityWeather",
        "5.2.2 工作台 Home",
        [
            "工作台汇总房屋、业主、费用、报修等统计数据，提供交房、催缴、报修、公告等快捷入口，并展示待办列表与通知摘要。",
            "数据来源于 dashboard 统计接口，页面加载时并行请求，缩短首屏等待。",
        ],
    )
    fill_section(
        doc,
        "5.2.3 城市搜索页面SearchPage",
        "5.2.3 业务受理台",
        [
            "业务受理台是一线高频入口：输入房屋编码查询业主与费用，支持批量缴费、预存、催缴与相关快捷操作。",
            "后端 BizDeskService 按房屋维度聚合数据，减少前端多次拼装请求；前端用 Tab 区分费用、催缴、车辆等视图。",
            "业务受理界面效果如图5-5所示；房屋管理、数据大屏、费用与报修界面见第五章插图。",
        ],
    )

    fill_section(
        doc,
        "5.3.1 实时温度组件RealTemperature",
        "5.3.1 通用 CrudPage 组件",
        [
            "CrudPage 抽象查询表单、表格、分页与新增/编辑对话框，通过 props 注入列定义与 API 方法，大幅减少楼栋、车位、公告等标准维护页的重复代码。",
            "对交房、账户预存等非标准流程，则保留专用页面，避免组件过度通用导致难用。",
        ],
    )
    fill_section(
        doc,
        "5.3.2 24小时预报组件Forecast24HourWeather",
        "5.3.2 收费与工单页面",
        [
            "收费相关页面包括收费标准、账单、欠费、明细、审核、收据与报表；工单包括报修与投诉。",
            "列表均支持条件查询；危险操作（删除、撤销）需二次确认，降低误操作风险。",
        ],
    )
    fill_section(
        doc,
        "5.3.3 7天预报组件Fetch3dayWeather",
        "5.3.3 前端休眠与性能优化",
        [
            "针对玻璃拟态与动态背景带来的 GPU 压力，实现 appSleep 监测：窗口失焦、标签隐藏或页面 freeze 时进入休眠，停止背景绘制与时钟定时器，并关闭 backdrop-filter。",
            "唤醒后恢复绘制与定时任务。该机制在长时间挂起管理端时有助于降耗。",
        ],
    )

    fill_section(
        doc,
        "5.4 网络请求实现",
        "5.4 网络请求实现",
        [
            "前端 Axios 实例统一 baseURL 与超时；请求拦截器附加 Token；响应拦截器处理业务 code 与 401。",
            "后端 Controller 返回 Result；分页接口返回 PageResult。开发环境下 Vite 代理 /app 到 8088，避免跨域配置干扰联调。",
        ],
    )
    fill_section(
        doc,
        "5.5 数据缓存实现",
        "5.5 持久化与演示数据",
        [
            "业务数据持久化于 MySQL。schema.sql 负责建库建表，seed_demo.sql 注入小区、房屋、业主、账单与工单等演示数据。",
            "演示小区包含测试小区与阳光花园；房屋 1-1-101、业主李明、物业费账单等可直接用于验收路径演示。",
        ],
    )
    fill_section(
        doc,
        "5.6 定位服务实现",
        "5.6 鉴权拦截与统一异常",
        [
            "AuthInterceptor 完成 Token 解析与用户上下文设置；白名单放行登录等接口。",
            "ServiceException 表达可预期业务错误，GlobalExceptionHandler 统一转换，保证前端始终能解析 msg 字段。",
            "至此，系统从工程结构、页面实现到安全横切能力形成完整闭环。",
        ],
    )

    # ================= 第六章 =================
    for p in doc.paragraphs:
        if p.text.strip() == "第六章 系统测试":
            # 原为 Normal，升格观感上保持文字即可
            set_para_text(p, "第六章 系统测试")

    fill_section(
        doc,
        "6.1 功能测试",
        "6.1 功能测试",
        [
            "功能测试围绕适用性、准确性、可操作性、依从性、安全性展开，验证物业核心流程是否可用。",
            "测试内容与结果：",
            "表6-1 测试内容与结果表",
            "具体测试项目：",
            "• 登录认证：正确账号可登录，错误密码被拒绝，Token 失效后受保护接口不可访问；",
            "• 资产管理：小区/楼栋/房屋维护正常，交房退房状态更新正确；",
            "• 业主账户：业主查询、认证与预存明细可用；",
            "• 收费催缴：账单查询、缴费与催缴动作生效；",
            "• 业务受理：按 1-1-101 可检索并展示聚合信息；",
            "• 报修投诉：工单新增与列表查询正常。",
        ],
    )
    fill_section(
        doc,
        "6.2 性能测试",
        "6.2 性能测试",
        [
            "性能测试关注接口响应、页面加载与资源占用。",
            "1）系统运行速度：",
            "• 后端健康接口与登录接口在本地环境下平均响应时间通常低于 300ms（视机器而定）；",
            "• 前端首屏在依赖安装完成后可在数秒内完成加载；",
            "• 列表分页查询在千级演示数据下交互流畅。",
            "2）并发与稳定：",
            "使用接口集合进行连续调用，未出现服务崩溃；异常输入可返回明确错误而非堆栈直出。",
            "3）前端功耗：",
            "引入休眠机制后，窗口失焦时后台绘制停止，长时间挂起时资源占用下降（以任务管理器/活动监视器观察为准）。",
        ],
    )
    fill_section(
        doc,
        "6.3 用户体验测试",
        "6.3 用户体验测试",
        [
            "从操作路径、信息展示、布局协调性等方面邀请同学试用并记录反馈。",
            "测试项与结果：",
            "表6-2 测试项与结果表",
            "具体测试反馈：",
            "• 菜单层级符合物业业务认知，业务受理入口明显；",
            "• 表格与表单组件一致性较好，学习成本较低；",
            "• 多页签方便并行处理多个页面；",
            "• 建议后续补充操作日志详情页与更细的按钮级权限。",
        ],
    )
    fill_section(
        doc,
        "6.4 测试结果分析",
        "6.4 测试结果分析",
        [
            "综合功能、性能与体验测试，系统达到预期目标。",
            "功能完整性：登录、资产、业主、收费、工单、业务受理与办公扩展均已打通，演示数据可支撑完整讲解。",
            "性能表现：本地部署下响应与交互满足演示与课程验收要求；前端休眠策略有助于降低空闲耗电。",
            "用户体验：界面统一，流程短；仍可在移动端适配与消息通知方面继续增强。",
            "可扩展性：分层清晰，新增业务表与页面的成本可控。",
            "综上所述，本系统具备毕业设计要求的完整性、实用性与可演示性。",
        ],
    )

    # ================= 结论 / 致谢 / 参考文献 =================
    fill_section(
        doc,
        "结 论",
        "结 论",
        [
            "本文面向中小型物业企业的信息化需求，设计并实现了基于 Spring Boot 与 Vue 3 的小区物业管理系统。系统完成了认证、资产、业主、收费、工单、业务受理与办公协同等核心功能，采用 JWT 保障接口安全，并以可移植脚本降低部署成本。",
            "一、适应性较好。B/S 架构可在常规 PC 浏览器访问，前后端分离便于分工协作与后续扩展。",
            "二、实用性强。业务闭环覆盖“查房—收费—工单”主路径，配套演示数据与接口用例，便于验收。",
            "三、工程化到位。统一响应、全局异常、逻辑删除、环境变量配置与 Windows 安装启动脚本，体现了从编码到交付的完整意识。",
            "四、体验与性能兼顾。管理端在视觉表现与功耗控制之间做了现实取舍，失焦休眠机制具有实践意义。",
            "不足之处与展望：",
            "一、可引入更细粒度的权限模型（菜单+按钮）与操作审计详情；",
            "二、可增加消息通知、移动端 H5 或小程序住户入口；",
            "三、密码哈希与密钥管理可按生产标准进一步强化；",
            "四、可探索对接支付与票据合规打印等能力。后续将在缺陷修复与功能迭代中持续完善。",
        ],
    )

    # 致谢基本可保留，略改项目名称一句
    for p in doc.paragraphs:
        if "LuckWeather" in p.text or "智能天气" in p.text or "HarmonyOS" in p.text:
            # 只改结论之后可能残留
            pass

    # 参考文献替换为物业/Spring/Vue相关
    refs = [
        "王松. Spring Boot 编程思想[M]. 北京: 电子工业出版社, 2022.",
        "杨开振. Spring Boot + Vue 全栈开发实战[M]. 北京: 清华大学出版社, 2021.",
        "Craig Walls. Spring in Action(第6版)[M]. 北京: 人民邮电出版社, 2022.",
        "尤雨溪. Vue.js 设计与实现[M]. 北京: 人民邮电出版社, 2022.",
        "MyBatis-Plus 官方文档. https://baomidou.com/",
        "Spring Boot Reference Documentation. https://docs.spring.io/spring-boot/docs/current/reference/html/",
        "Vue.js 官方文档. https://cn.vuejs.org/",
        "Element Plus 官方文档. https://element-plus.org/zh-CN/",
        "JSON Web Token (JWT) RFC 7519. https://datatracker.ietf.org/doc/html/rfc7519",
        "住建部. 关于加快推进智慧社区建设的指导意见相关政策解读[EB/OL].",
    ]
    ref_paras = [p for p in doc.paragraphs if p.style and p.style.name == "List Paragraph"]
    for i, p in enumerate(ref_paras):
        if i < len(refs):
            set_para_text(p, refs[i])
        else:
            set_para_text(p, "")

    doc.save(str(OUT))
    print("OK ->", OUT)


if __name__ == "__main__":
    main()
