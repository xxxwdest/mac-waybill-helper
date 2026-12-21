// SPDX-License-Identifier: MIT
import AppKit

final class PrintApp: NSObject, NSApplicationDelegate {
    private var window: NSWindow!
    private let status = NSTextField(labelWithString: "正在启动打印组件…")
    private let detail = NSTextField(wrappingLabelWithString: "首次启动可能需要约一分钟。")
    private let versionLabel = NSTextField(labelWithString: "当前组件：正在读取…")
    private let updateMessage = NSTextField(wrappingLabelWithString: "检查新版不会安装；升级会先备份，并在隔离环境中验证。")
    private let spinner = NSProgressIndicator()
    private var startButton: NSButton!, webButton: NSButton!, checkButton: NSButton!, upgradeButton: NSButton!, validateButton: NSButton!, rollbackButton: NSButton!
    private var busy = false
    private var updaterState: [String:Any] = [:]
    private let support = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/MacWaybillHelper")

    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu(), item = NSMenuItem(), appMenu = NSMenu()
        menu.addItem(item)
        appMenu.addItem(withTitle: "退出Mac 拼多多面单兼容助手", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        item.submenu = appMenu; NSApp.mainMenu = menu
        window = NSWindow(contentRect: NSRect(x:0,y:0,width:610,height:620),styleMask:[.titled,.closable,.miniaturizable],backing:.buffered,defer:false)
        window.title = "Mac 拼多多面单兼容助手"; window.isReleasedWhenClosed = false; window.center()
        let title = NSTextField(labelWithString:"Mac 拼多多面单兼容助手")
        title.font = .systemFont(ofSize:25,weight:.semibold)
        let subtitle = NSTextField(labelWithString:"BTP-L530  ·  76 × 130 mm  ·  旋转 180°")
        subtitle.textColor = .secondaryLabelColor
        status.font = .systemFont(ofSize:17,weight:.medium)
        detail.font = .systemFont(ofSize:13); detail.textColor = .secondaryLabelColor
        spinner.style = .spinning; spinner.controlSize = .small; spinner.isDisplayedWhenStopped = false
        let stateRow = NSStackView(views:[spinner,status]); stateRow.spacing = 10
        startButton = button("启动 / 检查组件",#selector(startService))
        webButton = button("打开风速打单",#selector(openFengsu))
        let printButtons = NSStackView(views:[startButton,webButton]); printButtons.spacing = 12
        let divider = NSBox(); divider.boxType = .separator
        let updateTitle = NSTextField(labelWithString:"官方组件更新")
        updateTitle.font = .systemFont(ofSize:15,weight:.semibold)
        versionLabel.font = .systemFont(ofSize:13)
        checkButton = button("检查新版",#selector(checkUpdate))
        upgradeButton = button("备份并升级",#selector(prepareUpdate))
        validateButton = button("验证升级",#selector(validateUpdate))
        rollbackButton = button("回退上一版",#selector(rollback))
        let updateButtons = NSStackView(views:[checkButton,upgradeButton,validateButton,rollbackButton]); updateButtons.spacing = 8
        updateMessage.font = .systemFont(ofSize:12); updateMessage.textColor = .secondaryLabelColor
        let note = NSTextField(wrappingLabelWithString:"安装时请自行阅读官方协议。升级验证不使用真实订单、不自动出纸或发货。关闭窗口后后台继续运行；请保持“隔空播放接收器”关闭。")
        note.font = .systemFont(ofSize:12); note.textColor = .secondaryLabelColor
        let stack = NSStackView(views:[title,subtitle,stateRow,detail,printButtons,divider,updateTitle,versionLabel,updateButtons,updateMessage,note])
        stack.orientation = .vertical; stack.alignment = .leading; stack.spacing = 16
        stack.translatesAutoresizingMaskIntoConstraints = false
        window.contentView!.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.leadingAnchor.constraint(equalTo:window.contentView!.leadingAnchor,constant:28),
            stack.trailingAnchor.constraint(equalTo:window.contentView!.trailingAnchor,constant:-28),
            stack.topAnchor.constraint(equalTo:window.contentView!.topAnchor,constant:26),
            divider.widthAnchor.constraint(equalTo:stack.widthAnchor),
            updateMessage.widthAnchor.constraint(equalTo:stack.widthAnchor),
            detail.widthAnchor.constraint(equalTo:stack.widthAnchor),
            note.widthAnchor.constraint(equalTo:stack.widthAnchor)
        ])
        window.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps:true)
        updateControls(); startService()
    }
    private func button(_ title:String,_ action:Selector)->NSButton {
        let b=NSButton(title:title,target:self,action:action);b.bezelStyle = .rounded;return b
    }
    private func updateControls() {
        let phase=updaterState["phase"] as? String ?? "idle"
        startButton.isEnabled = !busy && phase == "idle"
        webButton.isEnabled = !busy && phase == "idle"
        checkButton.isEnabled = !busy && phase == "idle"
        upgradeButton.isEnabled = !busy && phase == "idle" && (updaterState["available"] as? Bool ?? false)
        validateButton.isEnabled = !busy && (updaterState["can_validate"] as? Bool ?? false)
        rollbackButton.isEnabled = !busy && (updaterState["can_rollback"] as? Bool ?? false)
        if let current=updaterState["current_version"] as? String {
            versionLabel.stringValue="当前组件：\(current)" + ((updaterState["candidate_version"] as? String).map{"   ·   官方包：\($0)"} ?? "")
        }
    }
    private func invoke(_ args:[String])->(Int32,String) {
        let p=Process();p.executableURL=URL(fileURLWithPath:Bundle.main.object(forInfoDictionaryKey:"PythonExecutable") as? String ?? "/usr/bin/python3")
        p.arguments=args;p.currentDirectoryURL=support
        let pipe=Pipe();p.standardOutput=pipe;p.standardError=pipe
        do { try p.run();let data=pipe.fileHandleForReading.readDataToEndOfFile();p.waitUntilExit()
            return (p.terminationStatus,String(data:data,encoding:.utf8)?.trimmingCharacters(in:.whitespacesAndNewlines) ?? "")
        } catch {return (1,"无法启动操作，请确认应用安装完整。")}
    }
    private func perform(_ action:String,title:String,isStart:Bool=false) {
        guard !busy else{return}
        busy=true;status.stringValue=title;status.textColor = .labelColor;spinner.startAnimation(nil)
        detail.stringValue=isStart ? "请稍候；不会打印或发货。" : "请等待操作完成。";updateControls()
        DispatchQueue.global(qos:.userInitiated).async {[weak self] in
            guard let self=self else{return}
            let script=self.support.appendingPathComponent(isStart ? "start-client.py":"upgrade_manager.py").path
            let outcome=self.invoke(isStart ? [script]:[script,action])
            let result=(outcome.1.data(using:.utf8).flatMap{try? JSONSerialization.jsonObject(with:$0)} as? [String:Any]) ?? [:]
            let statusResult=self.invoke([self.support.appendingPathComponent("upgrade_manager.py").path,"status"])
            let state=(statusResult.1.data(using:.utf8).flatMap{try? JSONSerialization.jsonObject(with:$0)} as? [String:Any]) ?? [:]
            DispatchQueue.main.async {
                self.busy=false;self.spinner.stopAnimation(nil);self.updaterState=state
                let success=outcome.0==0
                let reverted=result["rolled_back"] as? Bool ?? false
                self.status.stringValue=isStart ? (success ? "打印组件已就绪":"组件尚未就绪") : (reverted ? "已回退旧版":(success ? "操作完成":"操作未完成"))
                self.status.textColor = success ? .systemGreen : (reverted ? .systemOrange:.systemRed)
                let message=result["message"] as? String ?? outcome.1
                self.detail.stringValue=message.isEmpty ? "请查看组件窗口提示。":message
                if !isStart {self.updateMessage.stringValue=message}
                else if (state["phase"] as? String ?? "idle") != "idle" {self.updateMessage.stringValue=state["message"] as? String ?? "有未完成升级，请验证或回退。"}
                self.updateControls()
            }
        }
    }
    @objc func startService(){perform("",title:"正在检查打印组件…",isStart:true)}
    @objc func checkUpdate(){perform("check",title:"正在检查官方新版…")}
    @objc func validateUpdate(){perform("validate",title:"正在验证升级…")}
    @objc func openFengsu(){NSWorkspace.shared.open(URL(string:"https://biaoqian.fengsutb.com/tpl/express")!)}
    @objc func prepareUpdate(){
        let alert=NSAlert();alert.messageText="备份并升级官方组件？"
        alert.informativeText="请先结束打印任务。程序会暂停接单、备份旧版，并在隔离副本中打开官方安装向导。请自行阅读并确认官方协议；安装完成后返回这里点击“验证升级”。检查失败将回退旧版，保留76×130 mm和旋转180°。"
        alert.addButton(withTitle:"备份并打开安装向导");alert.addButton(withTitle:"取消")
        alert.beginSheetModal(for:window){[weak self] response in
            if response == .alertFirstButtonReturn {self?.perform("prepare",title:"正在备份并准备升级…")}
        }
    }
    @objc func rollback(){
        let alert=NSAlert();alert.messageText="恢复上一版备份？"
        alert.informativeText="请先结束打印任务。程序会恢复旧版并重新验证连接，保留76×130 mm和旋转180°。不会打印或发货。"
        alert.addButton(withTitle:"回退并验证");alert.addButton(withTitle:"取消")
        alert.beginSheetModal(for:window){[weak self] response in
            if response == .alertFirstButtonReturn {self?.perform("rollback",title:"正在回退并验证…")}
        }
    }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool)->Bool {
        window.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true);return true
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool{false}
}
let app=NSApplication.shared
let delegate=PrintApp()
app.setActivationPolicy(.regular);app.delegate=delegate;app.run()
