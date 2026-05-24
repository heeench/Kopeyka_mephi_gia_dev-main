import AccountSettingsModal from "../components/AccountSettingsModal";
import FloatingNotice from "../components/FloatingNotice";
import ManagerModal from "../components/ManagerModal";
import Modal from "../components/Modal";
import Sidebar from "../components/Sidebar";
import VisualWorkbench from "../components/VisualWorkbench";
import WorkspaceOnboardingModal from "../components/WorkspaceOnboardingModal";

export default function DashboardPage(props) {
  const {
    balanceModalOpen,
    canApplyEdit,
    filteredManagers,
    generationStatus,
    interiorSettings,
    isSettingsModalOpen,
    isTabletSidebar,
    managerModalBusy,
    managerModalError,
    managerModalHistory,
    managerModalState,
    managerSearch,
    managersBusy,
    onAddManager,
    onActionModeChange,
    onApplyEdit,
    onCloseBalanceModal,
    onCloseManagerModal,
    onCloseSettingsModal,
    onCloseOnboardingModal,
    onCloseToast,
    onDeleteManager,
    onDownloadHistoryItem,
    onDownloadResult,
    onEditManager,
    onGenerationOptionsChange,
    onOpenHistoryPage,
    onOpenClientHistory,
    onManagerModalSubmit,
    onManagerSearchChange,
    onOpenBillingPage,
    onOpenModesPage,
    onOpenSettingsModal,
    onLogout,
    onRemoveUploadedFile,
    onResetActionChoice,
    onSelectAllSegments,
    onSelectClient,
    onShareHistoryItem,
    onShareResult,
    onShowWorkflowToast,
    onSidebarClose,
    onSidebarOpen,
    onInteriorSettingsChange,
    onTintSettingsChange,
    onToggleSegment,
    onUploadFiles,
    plans,
    remainingGenerations,
    resultPreview,
    actionMode,
    selectedClient,
    selectedFinish,
    selectedClientId,
    selectedColor,
    selectedSegmentIds,
    segmentationAssets,
    segmentationSegments,
    segmentationReady,
    session,
    setSelectedColor,
    setSelectedFinish,
    settingsInitialTab,
    sidebarOpen,
    toast,
    uploadedFiles,
    viewportMode,
    isOnboardingModalOpen,
  } = props;

  return (
    <main
      className={`dashboard-layout ${sidebarOpen ? "" : "sidebar-collapsed"} ${
        isTabletSidebar ? "tablet-sidebar" : ""
      } ${viewportMode === "mobile" ? "mobile-workspace" : ""}`}
    >
      <div className="ambient ambient-left"></div>
      <div className="ambient ambient-right"></div>
      <button
        aria-label="Закрыть боковое меню"
        className={`sidebar-backdrop ${sidebarOpen ? "visible" : ""}`}
        onClick={onSidebarClose}
        type="button"
      ></button>

        <Sidebar
        compactSidebar={isTabletSidebar}
        filteredManagers={filteredManagers}
        managersBusy={managersBusy}
        managerSearch={managerSearch}
        onAddManager={onAddManager}
        onClose={onSidebarClose}
        onDeleteManager={onDeleteManager}
        onEditManager={onEditManager}
        onOpenHistory={onOpenClientHistory}
        onOpenSettings={onOpenSettingsModal}
        onManagerSearchChange={onManagerSearchChange}
        onSelectClient={onSelectClient}
        selectedClientId={selectedClientId}
        session={session}
      />

      <section className="workspace">
        <VisualWorkbench
          actionMode={actionMode}
          canApplyEdit={canApplyEdit}
          generationStatus={generationStatus}
          onActionModeChange={onActionModeChange}
          onApplyEdit={onApplyEdit}
          onDownloadHistoryItem={onDownloadHistoryItem}
          onDownloadResult={onDownloadResult}
          onGenerationOptionsChange={onGenerationOptionsChange}
          onOpenHistoryPage={onOpenHistoryPage}
          onOpenModesPage={onOpenModesPage}
          filteredManagers={filteredManagers}
          interiorSettings={interiorSettings}
          onAddManager={onAddManager}
          onSelectClient={onSelectClient}
          selectedClient={selectedClient}
          onRemoveUploadedFile={onRemoveUploadedFile}
          onResetActionChoice={onResetActionChoice}
          onSelectAllSegments={onSelectAllSegments}
          onShareHistoryItem={onShareHistoryItem}
          onShareResult={onShareResult}
          onShowWorkflowToast={onShowWorkflowToast}
          onInteriorSettingsChange={onInteriorSettingsChange}
          onTintSettingsChange={onTintSettingsChange}
          onToggleSegment={onToggleSegment}
          onUploadFiles={onUploadFiles}
          resultPreview={resultPreview}
          selectedColor={selectedColor}
          selectedFinish={selectedFinish}
          segmentationAssets={segmentationAssets}
          selectedSegmentIds={selectedSegmentIds}
          segmentationSegments={segmentationSegments}
          segmentationReady={segmentationReady}
          setSelectedColor={setSelectedColor}
          setSelectedFinish={setSelectedFinish}
          uploadedFiles={uploadedFiles}
          remainingGenerations={remainingGenerations}
          sidebarOpen={sidebarOpen}
          onSidebarOpen={onSidebarOpen}
        />

        <WorkspaceOnboardingModal
          isOpen={isOnboardingModalOpen}
          onClose={onCloseOnboardingModal}
        />

        <ManagerModal
          busy={managerModalBusy}
          error={managerModalError}
          historyItems={managerModalHistory}
          manager={managerModalState.manager}
          mode={managerModalState.type}
          onClose={onCloseManagerModal}
          onSubmit={onManagerModalSubmit}
        />

        <AccountSettingsModal
          initialTab={settingsInitialTab}
          isOpen={isSettingsModalOpen}
          onClose={onCloseSettingsModal}
          onLogout={onLogout}
          onOpenBilling={onOpenBillingPage}
          plans={plans}
          session={session}
        />

        {balanceModalOpen && (
          <Modal onClose={onCloseBalanceModal} title="Лимит генераций исчерпан">
            <div className="modal-head">
              <p className="eyebrow">Генерации</p>
              <h3>Лимит генераций исчерпан</h3>
            </div>
            <p className="modal-note">Для новой генерации нужно подключить или обновить тариф.</p>
            <div className="modal-actions">
              <button className="settings-row" onClick={onCloseBalanceModal} type="button">
                Закрыть
              </button>
              <button
                className="primary-button"
                onClick={() => {
                  onCloseBalanceModal();
                  onOpenBillingPage();
                }}
                type="button"
              >
                Перейти к тарифам
              </button>
            </div>
          </Modal>
        )}

        <FloatingNotice
          autoCloseMs={3000}
          message={toast?.message}
          onClose={onCloseToast}
          title={toast?.title}
          tone={toast?.tone || "error"}
        />
      </section>
    </main>
  );
}
