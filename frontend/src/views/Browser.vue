<template>
  <div class="flex flex-col flex-1 min-h-0">
    <!-- ── Toolbar Row 1: App 상단 바에 Teleport ── -->
    <Teleport v-if="toolbarReady" to="#app-toolbar-slot">
      <div class="flex items-center gap-2 h-full px-3 overflow-x-auto scrollbar-none flex-1 min-w-0">
        <!-- 그룹1: 새로고침 -->
        <button class="btn-toolbar shrink-0" @click="forceReload" :title="t('browser.reload')">🔄</button>

        <!-- 되돌리기 / 다시 실행 (히스토리 있을 때만 표시) -->
        <template v-if="historyStore.canUndo || historyStore.canRedo">
          <div class="w-px h-4 bg-gray-200 dark:bg-gray-700 shrink-0"></div>
          <button
            class="btn-toolbar shrink-0 gap-1 flex items-center disabled:opacity-30"
            :disabled="!historyStore.canUndo || historyStore.busy"
            :title="historyStore.undoLabel ? t('browser.undoTitle', { label: historyStore.undoLabel }) : t('browser.undoEmpty')"
            @click="historyStore.undo(browserStore)"
          >↩ {{ t('browser.undoLabel') }}</button>
          <button
            class="btn-toolbar shrink-0 gap-1 flex items-center disabled:opacity-30"
            :disabled="!historyStore.canRedo || historyStore.busy"
            :title="historyStore.redoLabel ? t('browser.redoTitle', { label: historyStore.redoLabel }) : t('browser.redoEmpty')"
            @click="historyStore.redo(browserStore)"
          >{{ t('browser.redoLabel') }} ↪</button>
        </template>

        <template v-if="browserStore.selectedFolder && !browserStore.loading && browserStore.files.length > 0">
          <!-- 구분선 -->
          <div class="w-px h-4 bg-gray-200 dark:bg-gray-700 shrink-0"></div>

          <!-- 그룹2: 전체선택 / 태그편집 -->
          <button
            class="btn-toolbar shrink-0"
            :class="browserStore.checkedPaths.size > 0 ? 'btn-toolbar-active' : ''"
            @click="toggleSelectAll"
          >
            <template v-if="browserStore.checkedPaths.size === 0">{{ t('browser.selectAll') }}</template>
            <template v-else>{{ browserStore.checkedPaths.size }}/{{ browserStore.displayFiles.length }} ✕</template>
          </button>
          <button
            class="btn-toolbar shrink-0"
            :class="showPanel === 'tag' ? 'btn-toolbar-active' : ''"
            @click="openBatchPanel('tag')"
          >✏️ {{ $t('browser.editTag') }}</button>

          <!-- 구분선 -->
          <div class="w-px h-4 bg-gray-200 dark:bg-gray-700 shrink-0"></div>

          <!-- 자동태그 -->
          <button
            class="btn-toolbar !bg-green-100 !text-green-700 hover:!bg-green-200 dark:!bg-green-900/30 dark:!text-green-400 shrink-0"
            @click="openAutoTagDialog"
          >🏷 {{ t('browser.autoTag') }}</button>

          <!-- 파일명 변경 -->
          <button
            class="btn-toolbar !bg-orange-100 !text-orange-700 hover:!bg-orange-200 dark:!bg-orange-900/30 dark:!text-orange-400 disabled:opacity-40 shrink-0"
            @click="showRenameModal = true"
          >🔤 {{ t('browser.rename') }}</button>
          <button
            v-if="browserStore.currentArea === 'workspace'"
            class="btn-toolbar !bg-orange-100 !text-orange-700 hover:!bg-orange-200 dark:!bg-orange-900/30 dark:!text-orange-400 shrink-0"
            @click="showMoveToLibraryModal = true"
          >{{ t('browser.moveToLibrary.button') }}</button>

          <!-- 구분선 -->
          <div class="w-px h-4 bg-gray-200 dark:bg-gray-700 shrink-0"></div>

          <!-- LRC / YouTube MV -->
          <button
            class="btn-toolbar !bg-purple-100 !text-purple-700 hover:!bg-purple-200 dark:!bg-purple-900/30 dark:!text-purple-400 disabled:opacity-40 shrink-0"
            :disabled="fetchingLyrics || (browserStore.checkedPaths.size === 0 && browserStore.files.length === 0)"
            @click="showLrcDialog = true"
          >🎵 LRC</button>
          <button
            v-if="YOUTUBE_ENABLED"
            class="btn-toolbar !bg-red-100 !text-red-700 hover:!bg-red-200 dark:!bg-red-900/30 dark:!text-red-400 shrink-0 disabled:opacity-50"
            :disabled="searchingYoutube"
            @click="startYoutubeSearch"
          ><svg viewBox="0 0 24 24" fill="currentColor" class="w-3.5 h-3.5 shrink-0 inline-block mr-1"><path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>{{ searchingYoutube ? t('browser.ytBtnProgress', { current: ytProgress.current, total: ytProgress.total }) : t('browser.ytBtn') }}</button>

          <!-- 구분선 -->
          <div class="w-px h-4 bg-gray-200 dark:bg-gray-700 shrink-0"></div>

          <!-- 앨범카드 생성 -->
          <button
            class="btn-toolbar !bg-teal-100 !text-teal-700 hover:!bg-teal-200 dark:!bg-teal-900/30 dark:!text-teal-400 disabled:opacity-40 shrink-0"
            :disabled="exportingHtml"
            @click="exportFolderHtml"
          >🎴 {{ exportingHtml ? '...' : t('browser.exportHtml') }}</button>

          <!-- 구분선 -->
          <div class="w-px h-4 bg-gray-200 dark:bg-gray-700 shrink-0"></div>

          <!-- 마법사 -->
          <div class="relative shrink-0" ref="wizardMenuRef">
            <button
              class="btn-toolbar !bg-indigo-100 !text-indigo-700 hover:!bg-indigo-200 dark:!bg-indigo-900/30 dark:!text-indigo-400 flex items-center gap-1"
              :title="t('wizard.title')"
              @click="toggleWizardMenu"
            >🪄 {{ t('wizard.title') }}<span class="text-[10px] opacity-60">▾</span></button>
            <div
              v-if="showWizardMenu"
              class="fixed top-10 w-56 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl shadow-xl z-[200] py-1.5 overflow-y-auto max-h-72"
              :style="wizardMenuPos"
            >
              <!-- 프리셋 목록 -->
              <template v-if="wizardSavedPresets.length > 0">
                <p class="px-3 py-1 text-[10px] font-semibold text-gray-400 uppercase tracking-wider">{{ t('wizard.preset.selectTitle') }}</p>
                <button
                  v-for="preset in wizardSavedPresets"
                  :key="preset.id"
                  class="w-full flex items-center gap-2 px-3 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-indigo-50 dark:hover:bg-indigo-900/30 transition-colors text-left"
                  @click="openWizardWithPreset(preset)"
                >
                  <span class="text-base">🪄</span>
                  <span class="flex-1 truncate">{{ preset.name }}</span>
                </button>
                <div class="my-1 border-t border-gray-100 dark:border-gray-700" />
              </template>
              <!-- 기본 옵션 -->
              <button
                class="w-full flex items-center gap-2 px-3 py-2 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 transition-colors text-left"
                @click="openWizardSetup"
              >
                <span class="text-base">⚙️</span>
                <span>{{ t('wizard.preset.openSetup') }}</span>
              </button>
            </div>
          </div>
        </template>

        <template v-else-if="!browserStore.selectedFolder">
          <span class="text-xs text-gray-400 px-1">{{ $t('browser.selectFolder') }}</span>
        </template>
      </div>
    </Teleport>

    <!-- ── Toolbar Row 1 (모바일): App 상단 바 모바일 슬롯에 Teleport ── -->
    <Teleport v-if="toolbarReady" to="#app-toolbar-slot-mobile">
      <div class="flex items-center gap-1.5 h-full px-2 flex-1 min-w-0">
        <!-- 되돌리기 / 다시 실행 (히스토리 있을 때만 표시) -->
        <template v-if="historyStore.canUndo || historyStore.canRedo">
          <button
            class="w-8 h-8 flex items-center justify-center rounded-lg text-gray-600 dark:text-gray-400 disabled:opacity-30 hover:bg-gray-100 dark:hover:bg-gray-800 shrink-0 text-base"
            :disabled="!historyStore.canUndo || historyStore.busy"
            :title="historyStore.undoLabel ? t('browser.undoTitle', { label: historyStore.undoLabel }) : t('browser.undoEmpty')"
            @click="historyStore.undo(browserStore)"
          >↩</button>
          <button
            class="w-8 h-8 flex items-center justify-center rounded-lg text-gray-600 dark:text-gray-400 disabled:opacity-30 hover:bg-gray-100 dark:hover:bg-gray-800 shrink-0 text-base"
            :disabled="!historyStore.canRedo || historyStore.busy"
            :title="historyStore.redoLabel ? t('browser.redoTitle', { label: historyStore.redoLabel }) : t('browser.redoEmpty')"
            @click="historyStore.redo(browserStore)"
          >↪</button>
          <div v-if="browserStore.selectedFolder && !browserStore.loading && browserStore.files.length > 0" class="w-px h-4 bg-gray-200 dark:bg-gray-700 shrink-0"></div>
        </template>
        <div v-else-if="browserStore.selectedFolder && !browserStore.loading && browserStore.files.length > 0" class="w-px h-4 bg-gray-200 dark:bg-gray-700 shrink-0"></div>
        <!-- 전체선택 -->
        <button
          v-if="browserStore.selectedFolder && !browserStore.loading && browserStore.files.length > 0"
          class="btn-toolbar shrink-0 text-xs"
          :class="browserStore.checkedPaths.size > 0 ? 'btn-toolbar-active' : ''"
          @click="toggleSelectAll"
        >
          <template v-if="browserStore.checkedPaths.size === 0">{{ t('browser.selectAll') }}</template>
          <template v-else>{{ browserStore.checkedPaths.size }}/{{ browserStore.displayFiles.length }} ✕</template>
        </button>
        <!-- 새로고침 -->
        <button
          v-if="browserStore.selectedFolder && !browserStore.loading"
          class="w-8 h-8 flex items-center justify-center rounded-lg text-gray-500 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 shrink-0"
          :title="t('browser.reload')"
          @click="forceReload()"
        >🔄</button>
        <div class="flex-1"></div>
        <!-- 정렬 (모바일 — 전체선택 툴바와 같은 줄 우측) -->
        <FileSortControl
          v-if="browserStore.selectedFolder && !browserStore.loading && browserStore.files.length > 0"
          compact
          class="shrink-0"
        />
        <!-- 라이브러리로 버튼 (워크스페이스 전용) -->
        <button
          v-if="browserStore.currentArea === 'workspace'"
          class="btn-toolbar shrink-0 text-xs !bg-orange-100 !text-orange-700 dark:!bg-orange-900/30 dark:!text-orange-400"
          @click="showMoveToLibraryModal = true"
        >{{ t('browser.moveToLibrary.button') }}</button>
      </div>
    </Teleport>

    <!-- ── 모바일 액션 바텀시트 ── -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200 ease-out"
        leave-active-class="transition duration-150 ease-in"
        enter-from-class="opacity-0"
        leave-to-class="opacity-0"
      >
        <div v-if="browserStore.mobileMenuOpen" class="lg:hidden fixed inset-0 z-[120] flex flex-col justify-end" @click="browserStore.mobileMenuOpen = false">
          <div class="absolute inset-0 bg-black/40" />
          <Transition
            enter-active-class="transition duration-200 ease-out"
            leave-active-class="transition duration-150 ease-in"
            enter-from-class="translate-y-full"
            leave-to-class="translate-y-full"
          >
            <div v-if="browserStore.mobileMenuOpen" class="relative bg-white dark:bg-gray-900 rounded-t-2xl shadow-2xl max-h-[80vh] flex flex-col" @click.stop>
              <!-- 드래그 핸들 -->
              <div class="flex justify-center pt-3 pb-1 shrink-0">
                <div class="w-10 h-1 bg-gray-200 dark:bg-gray-700 rounded-full"></div>
              </div>

              <div class="overflow-y-auto flex-1 px-3 pb-2 space-y-0.5">
                <template v-if="browserStore.files.length > 0">
                  <!-- 태그 편집 -->
                  <button
                    class="w-full flex items-center gap-3 px-3 py-3.5 rounded-xl text-sm font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors text-left"
                    :class="showPanel === 'tag' ? 'bg-blue-50 dark:bg-blue-900/20 !text-blue-600 dark:!text-blue-400' : ''"
                    @click="openBatchPanel('tag'); browserStore.mobileMenuOpen = false"
                  ><span class="text-xl">✏️</span>{{ $t('browser.editTag') }}</button>

                  <!-- 자동 태그 -->
                  <button
                    class="w-full flex items-center gap-3 px-3 py-3.5 rounded-xl text-sm font-medium text-green-700 dark:text-green-400 bg-green-50 dark:bg-green-900/20 hover:bg-green-100 dark:hover:bg-green-900/30 transition-colors text-left"
                    @click="openAutoTagDialog(); browserStore.mobileMenuOpen = false"
                  ><span class="text-xl">🏷</span>{{ t('browser.autoTag') }}</button>

                  <!-- LRC (아이콘 시트로 열기) -->
                  <button
                    class="w-full flex items-center gap-3 px-3 py-3.5 rounded-xl text-sm font-medium text-purple-700 dark:text-purple-400 bg-purple-50 dark:bg-purple-900/20 hover:bg-purple-100 dark:hover:bg-purple-900/30 transition-colors text-left disabled:opacity-50"
                    :disabled="fetchingLyrics"
                    @click="showLrcDialog = true; browserStore.mobileMenuOpen = false"
                  >
                    <span class="text-xl">🎵</span>
                    <span class="flex-1">LRC</span>
                    <span class="text-xs opacity-40">▸</span>
                  </button>

                  <!-- YouTube MV -->
                  <button
                    v-if="YOUTUBE_ENABLED"
                    class="w-full flex items-center gap-3 px-3 py-3.5 rounded-xl text-sm font-medium text-red-700 dark:text-red-400 bg-red-50 dark:bg-red-900/20 hover:bg-red-100 dark:hover:bg-red-900/30 transition-colors text-left disabled:opacity-50"
                    :disabled="searchingYoutube"
                    @click="startYoutubeSearch(); browserStore.mobileMenuOpen = false"
                  >
                    <svg viewBox="0 0 24 24" fill="currentColor" class="w-5 h-5 shrink-0"><path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>
                    {{ searchingYoutube ? t('browser.ytBtnProgress', { current: ytProgress.current, total: ytProgress.total }) : t('browser.ytBtn') }}
                  </button>

                  <!-- HTML 생성 -->
                  <button
                    class="w-full flex items-center gap-3 px-3 py-3.5 rounded-xl text-sm font-medium text-teal-700 dark:text-teal-400 bg-teal-50 dark:bg-teal-900/20 hover:bg-teal-100 dark:hover:bg-teal-900/30 transition-colors text-left disabled:opacity-50"
                    :disabled="exportingHtml"
                    @click="exportFolderHtml(); browserStore.mobileMenuOpen = false"
                  ><span class="text-xl">🎴</span>{{ exportingHtml ? '...' : t('browser.exportHtml') }}</button>

                  <!-- 이름 변경 -->
                  <button
                    class="w-full flex items-center gap-3 px-3 py-3.5 rounded-xl text-sm font-medium text-orange-700 dark:text-orange-400 bg-orange-50 dark:bg-orange-900/20 hover:bg-orange-100 dark:hover:bg-orange-900/30 transition-colors text-left"
                    @click="showRenameModal = true; browserStore.mobileMenuOpen = false"
                  ><span class="text-xl">🔤</span>{{ t('browser.rename') }}</button>

                </template>

              </div>

              <!-- safe area -->
              <div class="shrink-0 pb-6"></div>
            </div>
          </Transition>
        </div>
      </Transition>
    </Teleport>

    <!-- ── LRC 소스 선택 다이얼로그 (PC + 모바일 공통) ── -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200 ease-out"
        leave-active-class="transition duration-150 ease-in"
        enter-from-class="opacity-0"
        leave-to-class="opacity-0"
      >
        <div v-if="showLrcDialog" class="fixed inset-0 z-[200] flex items-center justify-center px-4" @click.self="showLrcDialog = false">
          <div class="absolute inset-0 bg-black/50" @click="showLrcDialog = false" />
          <div class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-2xl w-full max-w-sm" @click.stop>
            <!-- 타이틀 -->
            <div class="flex items-center justify-between px-5 pt-5 pb-4 border-b border-gray-100 dark:border-gray-800">
              <p class="text-base font-semibold text-gray-900 dark:text-white">🎵 LRC 가사 검색</p>
              <button class="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 text-lg leading-none" @click="showLrcDialog = false">✕</button>
            </div>

            <!-- 소스 카드 -->
            <div class="grid grid-cols-3 gap-3 p-5">
              <!-- 알송 -->
              <button
                class="flex flex-col items-center gap-2 bg-teal-50 dark:bg-teal-900/20 hover:bg-teal-100 dark:hover:bg-teal-900/40 active:scale-95 rounded-2xl px-2 py-4 transition-all text-center"
                @click="startFetchLyrics('alsong'); showLrcDialog = false"
              >
                <img src="/logo/alsong.jpg" class="w-10 h-10 rounded-xl object-cover shadow-sm" alt="알송" />
                <span class="text-xs font-semibold text-teal-700 dark:text-teal-300">알송</span>
                <span class="text-[10px] text-gray-400 dark:text-gray-500 leading-tight">{{ t('browser.lrcAlsong') }}</span>
              </button>

              <!-- Bugs -->
              <button
                class="flex flex-col items-center gap-2 bg-purple-50 dark:bg-purple-900/20 hover:bg-purple-100 dark:hover:bg-purple-900/40 active:scale-95 rounded-2xl px-2 py-4 transition-all text-center"
                @click="startFetchLyrics('bugs'); showLrcDialog = false"
              >
                <img src="/logo/bugs.jpg" class="w-10 h-10 rounded-xl object-cover shadow-sm" alt="Bugs" />
                <span class="text-xs font-semibold text-purple-700 dark:text-purple-300">Bugs</span>
                <span class="text-[10px] text-gray-400 dark:text-gray-500 leading-tight">{{ t('browser.lrcBugs') }}</span>
              </button>

              <!-- LRCLIB -->
              <button
                class="flex flex-col items-center gap-2 bg-indigo-50 dark:bg-indigo-900/20 hover:bg-indigo-100 dark:hover:bg-indigo-900/40 active:scale-95 rounded-2xl px-2 py-4 transition-all text-center"
                @click="startFetchLyrics('lrclib'); showLrcDialog = false"
              >
                <div class="w-10 h-10 rounded-xl bg-indigo-100 dark:bg-indigo-900/50 flex items-center justify-center text-xl shadow-sm">📄</div>
                <span class="text-xs font-semibold text-indigo-700 dark:text-indigo-300">LRCLIB</span>
                <span class="text-[10px] text-gray-400 dark:text-gray-500 leading-tight">{{ t('browser.lrcLrclib') }}</span>
              </button>
            </div>

            <!-- 취소 -->
            <button
              class="w-full py-3.5 text-sm text-gray-500 dark:text-gray-400 hover:text-gray-800 dark:hover:text-white transition-colors border-t border-gray-100 dark:border-gray-800 rounded-b-2xl"
              @click="showLrcDialog = false"
            >{{ t('common.cancel') }}</button>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- ── Toolbar Row 2: 폴더 경로 ── -->
    <div class="shrink-0 h-8 border-b border-gray-100 dark:border-gray-800/60 bg-gray-50 dark:bg-gray-900/60">
      <div class="flex items-center h-full px-4 overflow-x-auto scrollbar-none gap-1 text-xs text-gray-500 dark:text-gray-400">
        <template v-if="browserStore.breadcrumb.length > 0">
          <!-- 영역 뱃지 -->
          <span
            v-if="browserStore.currentArea === 'workspace'"
            class="shrink-0 inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-orange-100 text-orange-600 dark:bg-orange-900/40 dark:text-orange-400 border border-orange-200 dark:border-orange-700"
          >WS</span>
          <span
            v-else-if="browserStore.currentArea === 'library'"
            class="shrink-0 inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-blue-100 text-blue-600 dark:bg-blue-900/40 dark:text-blue-400 border border-blue-200 dark:border-blue-700"
          >LIB</span>
          <!-- 루트 폴더 (첫 번째 crumb) — 현재 폴더와 같으면 생략 -->
          <button
            v-if="browserStore.breadcrumb.length > 1"
            class="hover:text-gray-900 dark:hover:text-white transition-colors truncate max-w-[160px]"
            @click="navigateToCrumb(browserStore.breadcrumb[0], 0)"
          >{{ breadcrumbAreaLabel }}</button>
          <span v-if="browserStore.breadcrumb.length > 1" class="text-gray-300 dark:text-gray-700 shrink-0 mx-0.5">-</span>
          <!-- 현재 폴더 (마지막 crumb) -->
          <button
            class="hover:text-gray-900 dark:hover:text-white transition-colors truncate text-gray-900 dark:text-white font-medium"
            :title="crumbRelPath(browserStore.breadcrumb.length - 1)"
            @click="navigateToCrumb(browserStore.breadcrumb[browserStore.breadcrumb.length - 1], browserStore.breadcrumb.length - 1)"
          >{{ browserStore.breadcrumb.length === 1 ? breadcrumbAreaLabel : browserStore.breadcrumb[browserStore.breadcrumb.length - 1].name }}</button>
          <!-- eztag 정리 완료 뱃지 -->
          <span
            v-if="browserStore.hasEztagReport"
            class="shrink-0 inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full text-[10px] font-semibold
                   bg-indigo-100 text-indigo-600 dark:bg-indigo-900/40 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-700"
            :title="$t('browser.eztagOrganized')"
          >
            <img src="/logo-icon.svg" class="w-3 h-3 rounded-sm" alt="" />
            {{ $t('browser.eztagOrganized') }}
          </span>
          <!-- 우측 그룹 — ml-auto 를 그룹에 한 번만 걸어야 한다.
               두 항목에 각각 걸면 남는 공간이 둘로 나뉘어 가운데로 밀린다. -->
          <div class="ml-auto shrink-0 flex items-center gap-1.5">
          <!-- 정렬 (PC 전용 — 경로 줄 우측). 모바일은 목록 위 한 줄로 따로 그린다. -->
          <FileSortControl
            v-if="browserStore.files.length > 0"
            compact
            class="hidden md:flex"
          />
          <!-- 폴더 인스펙터 토글 -->
          <button
            class="shrink-0 w-6 h-6 flex items-center justify-center rounded transition-colors"
            :class="showPanel === 'folder'
              ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400'
              : 'text-emerald-600/70 hover:text-emerald-600 dark:text-emerald-400/70 dark:hover:text-emerald-400 hover:bg-gray-100 dark:hover:bg-gray-800'"
            :title="$t('browser.folderPanel')"
            @click="showPanel = showPanel === 'folder' ? null : 'folder'"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 16 16" fill="none">
              <path d="M1.5 4.5v7a1 1 0 0 0 1 1h11a1 1 0 0 0 1-1V5.5a1 1 0 0 0-1-1H8L6.5 3h-4a1 1 0 0 0-1 1Z" stroke="currentColor" stroke-width="1.2" />
            </svg>
          </button>
          </div>
        </template>
        <span v-else class="text-gray-400 italic text-[11px]">{{ $t('browser.selectFolder') }}</span>
      </div>
    </div>

    <!-- LRC 진행 패널 (마법사 실행 중에는 숨김) -->
    <Transition enter-from-class="opacity-0 -translate-y-1" leave-to-class="opacity-0 -translate-y-1" enter-active-class="transition duration-200" leave-active-class="transition duration-150">
      <div v-if="(fetchingLyrics || lrcProgress.done) && wizardPhase !== 'running'" class="shrink-0 bg-purple-50 dark:bg-purple-900/20 border-b border-purple-100 dark:border-purple-800 px-4 py-2 flex items-center gap-3">
        <!-- 프로그레스 -->
        <span class="text-sm">🎵</span>
        <div class="flex-1 min-w-0">
          <div class="flex items-center justify-between mb-1">
            <span class="text-xs font-semibold text-purple-700 dark:text-purple-300">
              {{ fetchingLyrics ? t('browser.lrcSearching', { current: lrcProgress.current, total: lrcProgress.total, source: lrcProgress.sourceLabel }) : t('browser.lrcComplete') }}
            </span>
            <span class="text-xs text-purple-500 dark:text-purple-400">
              {{ lrcProgress.ok }}✅ {{ lrcProgress.notFound }}❌ {{ lrcProgress.noSync }}⚠️
            </span>
          </div>
          <div class="h-1 bg-purple-100 dark:bg-purple-800 rounded-full overflow-hidden">
            <div
              class="h-full bg-purple-500 rounded-full transition-all duration-300"
              :style="{ width: lrcProgress.total > 0 ? (lrcProgress.current / lrcProgress.total * 100) + '%' : (fetchingLyrics ? '100%' : '100%') }"
              :class="fetchingLyrics && lrcProgress.total === 0 ? 'animate-lrc-progress' : ''"
            />
          </div>
          <!-- 현재 파일 -->
          <p v-if="lrcProgress.currentFile" class="text-[10px] text-purple-500 dark:text-purple-400 truncate mt-0.5">{{ lrcProgress.currentFile }}</p>
        </div>
        <button v-if="lrcProgress.done" class="text-purple-400 hover:text-purple-600 text-xs shrink-0" @click="jobStore.clearLrcJob()">✕</button>
      </div>
    </Transition>

    <!-- YouTube MV 검색 진행 패널 (마법사 실행 중에는 숨김) -->
    <Transition enter-from-class="opacity-0 -translate-y-1" leave-to-class="opacity-0 -translate-y-1" enter-active-class="transition duration-200" leave-active-class="transition duration-150">
      <div v-if="YOUTUBE_ENABLED && (searchingYoutube || ytProgress.done) && wizardPhase !== 'running'" class="shrink-0 bg-red-50 dark:bg-red-900/20 border-b border-red-100 dark:border-red-800">
        <!-- 진행 표시 -->
        <div class="px-4 py-2 flex items-center gap-3">
          <svg viewBox="0 0 24 24" fill="currentColor" class="w-4 h-4 text-red-500 shrink-0">
            <path d="M23.495 6.205a3.007 3.007 0 0 0-2.088-2.088c-1.87-.501-9.396-.501-9.396-.501s-7.507-.01-9.396.501A3.007 3.007 0 0 0 .527 6.205a31.247 31.247 0 0 0-.522 5.805 31.247 31.247 0 0 0 .522 5.783 3.007 3.007 0 0 0 2.088 2.088c1.868.502 9.396.502 9.396.502s7.506 0 9.396-.502a3.007 3.007 0 0 0 2.088-2.088 31.247 31.247 0 0 0 .5-5.783 31.247 31.247 0 0 0-.5-5.805zM9.609 15.601V8.408l6.264 3.602z"/>
          </svg>
          <div class="flex-1 min-w-0">
            <div class="flex items-center justify-between mb-1">
              <span class="text-xs font-semibold text-red-700 dark:text-red-300">
                {{ searchingYoutube
                  ? t('browser.ytSearching', { current: ytProgress.current, total: ytProgress.total })
                  : t('browser.ytDone', { n: ytProgress.found }) }}
              </span>
              <span class="text-xs text-red-500 dark:text-red-400">
                {{ ytProgress.found }}✅ {{ ytProgress.current - ytProgress.found }}❌
              </span>
            </div>
            <div class="h-1 bg-red-100 dark:bg-red-800 rounded-full overflow-hidden">
              <div
                class="h-full bg-red-500 rounded-full transition-all duration-300"
                :style="{ width: ytProgress.total > 0 ? (ytProgress.current / ytProgress.total * 100) + '%' : '0%' }"
              />
            </div>
            <p v-if="ytProgress.currentFile && searchingYoutube" class="text-[10px] text-red-500 dark:text-red-400 truncate mt-0.5">{{ ytProgress.currentFile }}</p>
          </div>
          <button v-if="ytProgress.done" class="text-red-400 hover:text-red-600 text-xs shrink-0" @click="jobStore.clearYoutubeJob()">✕</button>
        </div>
        <!-- 결과 목록 (완료 후 표시) -->
        <div v-if="ytProgress.done && ytResults.length > 0" class="max-h-44 overflow-y-auto border-t border-red-100 dark:border-red-800">
          <div
            v-for="r in ytResults"
            :key="r.path"
            class="flex items-center gap-2 px-4 py-1 text-xs border-b border-red-50 dark:border-red-900/30 last:border-0"
          >
            <span class="shrink-0">{{ r.found ? '✅' : '❌' }}</span>
            <span class="flex-1 truncate text-gray-700 dark:text-gray-300">{{ r.title }}</span>
            <button
              v-if="r.url && r.is_official"
              class="shrink-0 text-red-500 hover:text-red-600 flex items-center"
              :title="t('browser.ytWatch')"
              @click.stop="openYtDialog(r.url)"
            >
              <svg viewBox="0 0 24 24" fill="currentColor" class="w-3.5 h-3.5">
                <path d="M23.495 6.205a3.007 3.007 0 0 0-2.088-2.088c-1.87-.501-9.396-.501-9.396-.501s-7.507-.01-9.396.501A3.007 3.007 0 0 0 .527 6.205a31.247 31.247 0 0 0-.522 5.805 31.247 31.247 0 0 0 .522 5.783 3.007 3.007 0 0 0 2.088 2.088c1.868.502 9.396.502 9.396.502s7.506 0 9.396-.502a3.007 3.007 0 0 0 2.088-2.088 31.247 31.247 0 0 0 .5-5.783 31.247 31.247 0 0 0-.5-5.805zM9.609 15.601V8.408l6.264 3.602z"/>
              </svg>
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- 태그 기반 파일명 변경 모달 -->
    <RenameByTagsModal
      v-if="showRenameModal"
      :files="renameTargetFiles"
      @close="showRenameModal = false; if (_wizardRenameResolve) { const fn = _wizardRenameResolve; _wizardRenameResolve = null; fn() }"
      @renamed="_wizardRenameResolve ? onRenameForWizard($event) : onRenamed($event)"
    />

    <!-- 폴더 이동 모달 -->
    <MoveToDestinationModal
      v-if="showMoveModal"
      :source-path="browserStore.selectedFolder?.path || ''"
      :source-file-count="browserStore.files.length"
      @close="showMoveModal = false"
      @moved="onMoved"
    />

    <!-- 라이브러리로 이동 모달 (워크스페이스 → 라이브러리) -->
    <MoveToLibraryModal
      v-if="showMoveToLibraryModal"
      :source-path="browserStore.selectedFolder?.path || ''"
      :source-file-count="browserStore.files.length"
      @close="showMoveToLibraryModal = false"
      @moved="onMovedToLibrary"
    />

    <!-- AI 커버아트 생성 모달 (개발 중단)
    <AICoverModal
      v-if="showAICoverModal"
      :folder-path="browserStore.selectedFolder?.path || ''"
      @close="showAICoverModal = false"
      @applied="onAICoverApplied"
    />
    -->

    <!-- ── Content area ── -->
    <div class="relative flex-1 flex overflow-hidden min-h-0">
      <!-- HTML 파일 뷰어 -->
      <div v-if="browserStore.selectedExtraFile?.file_type === 'html'" class="flex-1 flex flex-col min-h-0">
        <div class="shrink-0 grid grid-cols-[1fr_auto] items-center gap-2 px-4 py-2 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800">
          <span class="text-xs text-gray-500 truncate min-w-0">{{ browserStore.selectedExtraFile.filename }}</span>
          <button
            class="text-xs text-gray-400 hover:text-gray-700 dark:hover:text-white whitespace-nowrap"
            @click="browserStore.selectExtraFile(null)"
          >✕ {{ t('common.close') }}</button>
        </div>
        <iframe
          :src="`/api/browse/extra-file?path=${encodeURIComponent(browserStore.selectedExtraFile.path)}`"
          class="flex-1 w-full border-none bg-white"
          sandbox="allow-scripts allow-popups"
        ></iframe>
      </div>

      <!-- File list -->
      <div
        v-else
        ref="tableContainerRef"
        class="flex-1 overflow-auto min-h-0 relative select-none"
        :class="showPanel ? 'hidden sm:block' : ''"
        @mousedown="onTableMouseDown"
      >
        <!-- 드래그 선택 오버레이 -->
        <div
          v-if="dragActive"
          class="pointer-events-none absolute border border-blue-400 bg-blue-400/10 z-20 rounded-sm"
          :style="dragOverlayStyle"
        />
        <!-- Empty state -->
        <div v-if="!browserStore.selectedFolder" class="flex flex-col items-center justify-center h-full text-center p-8">
          <p class="text-4xl mb-3">📁</p>
          <p class="text-gray-500 dark:text-gray-400 text-sm">{{ $t('browser.selectFolderHint') }}</p>
        </div>

        <div v-else-if="browserStore.loading" class="flex items-center justify-center h-32">
          <p class="text-gray-400 text-sm">{{ $t('common.loading') }}</p>
        </div>

        <!-- 큰 폴더 확인 대기 중에는 files/subfolders 가 비어 있지만 "폴더가 없습니다"가
             아니다. 확인 패널을 띄워야 하므로 이 빈 상태에서 제외한다. -->
        <div v-else-if="!browserStore.pendingLargeFolder && browserStore.files.length === 0 && (browserStore.subfolders?.length ?? 0) === 0" class="flex flex-col items-center justify-center h-32 text-center p-4">
          <p class="text-gray-400 text-sm">{{ $t('browser.noFiles') }}</p>
        </div>

        <template v-else>
          <!-- 권한 경고 -->
          <div v-if="browserStore.fileWarning" class="mx-4 mt-3 px-3 py-2 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-lg text-xs text-yellow-700 dark:text-yellow-400">
            ⚠️ {{ browserStore.fileWarning }}
          </div>

          <!-- ── 합쳐 보기 안내 줄 ──
               디스크 분할 앨범(Disc1/Disc2 …)은 자동으로 합쳐 보여준다.
               합쳐 본 상태에서는 하위 폴더 목록이 사라지므로, 디스크 하나만
               보고 싶을 때 돌아갈 출구가 반드시 있어야 한다. -->
          <div
            v-if="browserStore.isRecursiveMode && browserStore.folderGroups.length > 0"
            class="mx-4 mt-3 px-3 py-2 flex items-center gap-2 rounded-lg bg-indigo-50 dark:bg-indigo-900/20 border border-indigo-200 dark:border-indigo-800"
          >
            <span class="text-sm shrink-0">💿</span>
            <span class="text-xs text-indigo-700 dark:text-indigo-300 truncate">
              {{ t('browser.recursiveSummary', {
                   folders: browserStore.folderGroups.length,
                   files: browserStore.files.length }) }}
            </span>
            <button
              class="ml-auto shrink-0 px-2 py-0.5 rounded-lg text-[11px] text-indigo-700 dark:text-indigo-300 border border-indigo-300 dark:border-indigo-700 hover:bg-indigo-100 dark:hover:bg-indigo-900/40 transition-colors"
              @click="browserStore.exitRecursive()"
            >{{ t('browser.recursiveExit') }}</button>
          </div>

          <!-- 큰 폴더: 바로 읽지 않고 확인을 받는다 -->
          <div v-if="browserStore.pendingLargeFolder" class="mx-4 mt-3 px-4 py-4 rounded-2xl border-2 border-amber-300 dark:border-amber-700 bg-amber-50 dark:bg-amber-900/20">
            <div class="flex items-start gap-3">
              <span class="text-xl shrink-0">⏳</span>
              <div class="min-w-0 flex-1">
                <p class="text-sm font-semibold text-amber-900 dark:text-amber-200">
                  {{ t('browser.largeFolderTitle', { n: browserStore.pendingLargeFolder.count }) }}
                </p>
                <p class="text-xs text-amber-800/80 dark:text-amber-300/80 mt-1 leading-relaxed">
                  {{ t('browser.largeFolderBody', { threshold: browserStore.pendingLargeFolder.threshold }) }}
                </p>
                <div class="flex flex-wrap items-center gap-2 mt-3">
                  <button
                    class="px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-xs font-semibold transition-colors disabled:opacity-60"
                    :disabled="browserStore.loading"
                    @click="browserStore.confirmLargeFolder()"
                  >{{ browserStore.loading ? t('common.loading') : t('browser.largeFolderLoad') }}</button>
                  <span class="text-[11px] text-amber-700/70 dark:text-amber-400/70">{{ t('browser.largeFolderHint') }}</span>
                </div>
              </div>
            </div>
          </div>

          <!-- 하위 폴더 그리드 -->
          <div v-if="(browserStore.subfolders?.length ?? 0) > 0" class="px-4 pt-3 pb-2">
            <div class="flex items-center gap-2 mb-2 flex-wrap">
              <p class="text-[10px] font-semibold text-gray-400 uppercase tracking-wider shrink-0">{{ t('browser.subfolders') }}</p>
              <!-- 폴더 검색 — 하위 폴더가 많은 아티스트 폴더에서 찾아 들어갈 때 쓴다 -->
              <div class="relative shrink-0">
                <input
                  v-model="browserStore.folderFilterText"
                  type="text"
                  autocomplete="off"
                  class="w-36 sm:w-56 pl-6 pr-6 py-1 text-xs rounded-lg border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-200 placeholder:text-gray-400 focus:outline-none focus:ring-1 focus:ring-blue-400"
                  :placeholder="t('browser.folderSearchPlaceholder')"
                />
                <span class="absolute left-2 top-1/2 -translate-y-1/2 text-[11px] text-gray-400 pointer-events-none">🔍</span>
                <button
                  v-if="browserStore.folderFilterText"
                  class="absolute right-1.5 top-1/2 -translate-y-1/2 w-4 h-4 flex items-center justify-center rounded-full text-[10px] text-gray-400 hover:text-gray-700 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-700"
                  :title="t('common.cancel')"
                  @click="browserStore.folderFilterText = ''"
                >✕</button>
              </div>
              <span v-if="browserStore.folderFilterText" class="text-[10px] text-gray-400 shrink-0">
                {{ t('browser.folderSearchCount', { n: browserStore.sortedSubfolders.length, total: browserStore.subfolders.length }) }}
              </span>
              <!-- 자동 재귀는 하위 폴더가 많으면 건너뛴다. 직접 전체를 보고 싶을 때의 진입점. -->
              <button
                v-if="!browserStore.isRecursiveMode && browserStore.selectedFolder"
                class="ml-auto px-2 py-0.5 rounded-lg text-[11px] text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-800 hover:bg-indigo-50 dark:hover:bg-indigo-900/20 transition-colors shrink-0"
                @click="loadAllSubfolderFiles"
              >{{ t('browser.showAllSubfolderFiles', { n: browserStore.subfolders.length }) }}</button>
            </div>
            <!-- 탐색기형 한 줄 목록 -->
            <div class="border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden">
              <!-- 정렬 헤더 -->
              <div class="flex items-center gap-2 px-3 py-1.5 bg-gray-50 dark:bg-gray-800/60 border-b border-gray-200 dark:border-gray-700 text-[11px] font-medium text-gray-500 dark:text-gray-400 select-none">
                <button
                  class="flex-1 min-w-0 text-left hover:text-gray-900 dark:hover:text-white transition-colors"
                  @click="browserStore.setFolderSort('name')"
                >
                  {{ t('browser.colFolderName') }}
                  <span v-if="browserStore.folderSortKey === 'name'" class="ml-0.5 text-indigo-500">{{ browserStore.folderSortOrder === 'asc' ? '↑' : '↓' }}</span>
                </button>
                <button
                  class="shrink-0 w-auto sm:w-40 text-right hover:text-gray-900 dark:hover:text-white transition-colors"
                  :title="t('browser.sortByModifiedHint')"
                  @click="browserStore.setFolderSort('modified_time')"
                >
                  <span v-if="browserStore.subfolderMetaLoading" class="text-gray-400">…</span>
                  {{ t('browser.colModified') }}
                  <span v-if="browserStore.folderSortKey === 'modified_time'" class="ml-0.5 text-indigo-500">{{ browserStore.folderSortOrder === 'asc' ? '↑' : '↓' }}</span>
                </button>
              </div>

              <!-- 폴더 행 -->
              <!-- 파일이 같이 있을 때만 높이를 제한한다. 폴더만 있는 화면에서
                   420px 로 묶으면 바깥 공간이 남는데도 안쪽 스크롤로 반만 보인다. -->
              <div
                class="divide-y divide-gray-100 dark:divide-gray-800"
                :class="browserStore.files.length > 0 ? 'max-h-[420px] overflow-y-auto' : ''"
              >
                <p
                  v-if="browserStore.folderFilterText && browserStore.sortedSubfolders.length === 0"
                  class="px-3 py-6 text-center text-xs text-gray-400"
                >{{ t('browser.noFilterResults') }}</p>
                <button
                  v-for="folder in browserStore.sortedSubfolders"
                  :key="folder.path"
                  :data-folder-path="folder.path"
                  class="w-full flex items-center gap-2 px-3 py-2 transition-colors text-left group"
                  :class="folder.path === browserStore.highlightFolderPath
                    ? 'bg-amber-50 dark:bg-amber-900/20 ring-1 ring-inset ring-amber-300 dark:ring-amber-700'
                    : 'bg-white dark:bg-gray-900 hover:bg-blue-50 dark:hover:bg-blue-900/20'"
                  @click="enterSubfolder(folder)"
                >
                  <span class="text-yellow-400 text-base shrink-0">📁</span>
                  <span class="flex-1 min-w-0 text-sm text-gray-700 dark:text-gray-300 group-hover:text-blue-700 dark:group-hover:text-blue-300 truncate" :title="folder.name">{{ folder.name }}</span>
                  <span
                    v-if="folder.path === browserStore.highlightFolderPath"
                    class="shrink-0 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300"
                  >{{ t('browser.lastOpened') }}</span>
                  <span class="hidden sm:block shrink-0 w-40 text-right text-[11px] font-mono text-gray-400 dark:text-gray-500">{{ folder.modified_time ? formatFolderTime(folder.modified_time) : '' }}</span>
                  <span class="shrink-0 text-gray-300 dark:text-gray-600 group-hover:text-blue-400">›</span>
                </button>
              </div>
            </div>
            <div v-if="browserStore.files.length > 0" class="mt-3 border-t border-gray-100 dark:border-gray-800"></div>
          </div>

          <!-- 앨범 설명 -->
          <div v-if="browserStore.albumDescription" class="mx-4 mt-2 mb-1 px-4 py-3 bg-gray-50 dark:bg-gray-800/60 border border-gray-200 dark:border-gray-700 rounded-xl">
            <p class="text-[10px] font-semibold text-gray-400 uppercase tracking-wider mb-1.5">{{ t('browser.albumIntro') }}</p>
            <p class="text-xs text-gray-600 dark:text-gray-400 leading-relaxed whitespace-pre-wrap line-clamp-4" :title="browserStore.albumDescription">{{ browserStore.albumDescription }}</p>
          </div>

          <!-- ── 모바일 extra 파일 (html, 이미지 등) ── -->
          <div v-if="browserStore.extraFiles.length > 0" class="md:hidden px-3 pt-2 pb-1 flex flex-wrap gap-1.5">
            <button
              v-for="ef in browserStore.extraFiles.filter(f => f.file_type !== 'lrc')"
              :key="ef.path"
              class="flex items-center gap-1 px-2 py-1 rounded-lg text-xs transition-colors"
              :class="ef.file_type === 'html'
                ? 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-400'
                : 'bg-pink-100 dark:bg-pink-900/30 text-pink-700 dark:text-pink-400'"
              @click="ef.file_type === 'image' ? (mobileImageFile = ef, showMobileImageModal = true) : browserStore.selectExtraFile(ef)"
            >
              <span class="font-mono text-[10px] uppercase">{{ ef.filename.split('.').pop() }}</span>
              <span class="truncate max-w-[120px]">{{ ef.filename }}</span>
            </button>
          </div>

          <!-- ── 모바일 카드 뷰 (md 미만) ── -->
          <div v-if="browserStore.displayFiles.length > 0" class="md:hidden">
            <!-- 그룹 모드 (하위폴더 포함 로드) -->
            <template v-if="browserStore.displayGroups.length > 0">
              <template v-for="group in browserStore.displayGroups" :key="group.folder_path">
                <div class="px-4 py-1.5 bg-gray-50 dark:bg-gray-800/80 border-y border-gray-200 dark:border-gray-700/60 flex items-center gap-2 select-none">
                  <span class="text-yellow-400 text-xs shrink-0">📁</span>
                  <span class="text-xs font-semibold text-gray-600 dark:text-gray-300 truncate">{{ group.relative_path || group.folder_name }}</span>
                  <span class="text-[10px] text-gray-400 shrink-0">{{ group.files.length }}곡</span>
                </div>
                <div class="divide-y divide-gray-100 dark:divide-gray-800">
                  <div
                    v-for="file in group.files"
                    :key="file.path"
              class="flex items-center gap-3 px-3 py-2.5 cursor-pointer transition-colors select-none"
              :class="browserStore.selectedFile?.path === file.path
                ? 'bg-blue-50 dark:bg-blue-900/20 border-l-2 border-blue-400 dark:border-blue-500'
                : browserStore.checkedPaths.has(file.path)
                ? 'bg-blue-50/60 dark:bg-blue-900/15 border-l-2 border-blue-300 dark:border-blue-600'
                : 'hover:bg-gray-50 dark:hover:bg-gray-800/50 border-l-2 border-transparent'"
              @click="onMobileCardClick(file)"
              @touchstart.passive="onMobileTouchStart(file)"
              @touchend.passive="onMobileTouchEnd"
              @touchmove.passive="onMobileTouchMove"
            >
              <!-- 커버 (선택 모드 시 체크박스 오버레이) -->
              <div class="w-10 h-10 rounded overflow-hidden bg-gray-100 dark:bg-gray-800 flex items-center justify-center shrink-0 relative">
                <img v-if="file.has_cover" :src="`/api/browse/file-cover?path=${encodeURIComponent(file.path)}`" class="w-full h-full object-cover" />
                <span v-else class="text-gray-300 dark:text-gray-600 text-sm">🎵</span>
                <!-- 선택 모드 체크박스 오버레이 -->
                <div
                  v-if="mobileSelectMode"
                  class="absolute inset-0 flex items-center justify-center transition-colors"
                  :class="browserStore.checkedPaths.has(file.path)
                    ? 'bg-blue-500/80'
                    : 'bg-black/30'"
                >
                  <svg v-if="browserStore.checkedPaths.has(file.path)" viewBox="0 0 24 24" fill="none" class="w-6 h-6 text-white" stroke="currentColor" stroke-width="3">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"/>
                  </svg>
                  <div v-else class="w-5 h-5 rounded-full border-2 border-white/80"></div>
                </div>
              </div>
              <!-- 정보 -->
              <div class="flex-1 min-w-0">
                <div class="flex items-center gap-1.5">
                  <p class="text-sm font-medium text-gray-900 dark:text-white truncate">{{ file.title || file.filename }}</p>
                  <span v-if="file.file_format" class="text-[9px] font-mono font-semibold px-1 py-0.5 rounded shrink-0" :class="formatBadgeClass(file.file_format)">{{ file.file_format }}</span>
                  <span v-if="file.has_lrc" class="text-[9px] font-semibold px-1 py-0.5 rounded bg-purple-100 dark:bg-purple-900/40 text-purple-600 dark:text-purple-400 shrink-0">LRC</span>
                  <span v-if="file.auto_tag_status === 'no_match'"
                    class="text-[9px] font-semibold px-1 py-0.5 rounded bg-amber-100 dark:bg-amber-900/40 text-amber-600 dark:text-amber-400 shrink-0"
                    :title="t('filenameAutoTag.noMatchBadgeTitle')"
                  >{{ t('filenameAutoTag.noMatchBadge') }}</span>
                  <button
                    v-if="YOUTUBE_ENABLED && file.youtube_url"
                    class="shrink-0 inline-flex items-center justify-center text-red-500 hover:text-red-600 transition-colors"
                    :title="t('browser.ytWatch')"
                    @click.stop="openYtDialog(file.youtube_url)"
                  >
                    <svg viewBox="0 0 24 24" fill="currentColor" class="w-3 h-3"><path d="M23.495 6.205a3.007 3.007 0 0 0-2.088-2.088c-1.87-.501-9.396-.501-9.396-.501s-7.507-.01-9.396.501A3.007 3.007 0 0 0 .527 6.205a31.247 31.247 0 0 0-.522 5.805 31.247 31.247 0 0 0 .522 5.783 3.007 3.007 0 0 0 2.088 2.088c1.868.502 9.396.502 9.396.502s7.506 0 9.396-.502a3.007 3.007 0 0 0 2.088-2.088 31.247 31.247 0 0 0 .5-5.783 31.247 31.247 0 0 0-.5-5.805zM9.609 15.601V8.408l6.264 3.602z"/></svg>
                  </button>
                </div>
                <p class="text-xs text-gray-500 dark:text-gray-400 truncate">{{ file.artist }}<span v-if="file.artist && file.album_title"> · </span>{{ file.album_title }}</p>
                <div class="flex items-center gap-2 text-[10px] text-gray-400 mt-0.5">
                  <span v-if="file.track_no">{{ t('browser.trackNo', { n: file.track_no }) }}</span>
                  <span v-if="file.year">{{ file.year }}</span>
                  <span v-if="file.duration">{{ formatDuration(file.duration) }}</span>
                  <span v-if="file.bitrate">{{ file.bitrate }}k</span>
                </div>
              </div>
              <!-- 플레이 버튼 -->
              <button
                class="shrink-0 w-8 h-8 flex items-center justify-center rounded-full text-gray-300 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-900/30 transition-colors"
                :class="currentPlay?.path === file.path ? 'text-blue-500' : ''"
                :title="t('browser.play')"
                @click.stop="currentPlay = file"
              >{{ currentPlay?.path === file.path ? '⏸' : '▶' }}</button>
                  </div>
                </div>
              </template>
            </template>
            <!-- 단일 폴더 플랫 리스트 -->
            <div v-else class="divide-y divide-gray-100 dark:divide-gray-800">
              <div
                v-for="file in browserStore.displayFiles"
                :key="file.path"
                class="flex items-center gap-3 px-3 py-2.5 cursor-pointer transition-colors select-none"
                :class="browserStore.selectedFile?.path === file.path
                  ? 'bg-blue-50 dark:bg-blue-900/20 border-l-2 border-blue-400 dark:border-blue-500'
                  : browserStore.checkedPaths.has(file.path)
                  ? 'bg-blue-50/60 dark:bg-blue-900/15 border-l-2 border-blue-300 dark:border-blue-600'
                  : 'hover:bg-gray-50 dark:hover:bg-gray-800/50 border-l-2 border-transparent'"
                @click="onMobileCardClick(file)"
                @touchstart.passive="onMobileTouchStart(file)"
                @touchend.passive="onMobileTouchEnd"
                @touchmove.passive="onMobileTouchMove"
              >
                <div class="w-10 h-10 rounded overflow-hidden bg-gray-100 dark:bg-gray-800 flex items-center justify-center shrink-0 relative">
                  <img v-if="file.has_cover" :src="`/api/browse/file-cover?path=${encodeURIComponent(file.path)}`" class="w-full h-full object-cover" />
                  <span v-else class="text-gray-300 dark:text-gray-600 text-sm">🎵</span>
                  <div
                    v-if="mobileSelectMode"
                    class="absolute inset-0 flex items-center justify-center transition-colors"
                    :class="browserStore.checkedPaths.has(file.path) ? 'bg-blue-500/80' : 'bg-black/30'"
                  >
                    <svg v-if="browserStore.checkedPaths.has(file.path)" viewBox="0 0 24 24" fill="none" class="w-6 h-6 text-white" stroke="currentColor" stroke-width="3">
                      <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"/>
                    </svg>
                    <div v-else class="w-5 h-5 rounded-full border-2 border-white/80"></div>
                  </div>
                </div>
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-1.5">
                    <p class="text-sm font-medium text-gray-900 dark:text-white truncate">{{ file.title || file.filename }}</p>
                    <span v-if="file.file_format" class="text-[9px] font-mono font-semibold px-1 py-0.5 rounded shrink-0" :class="formatBadgeClass(file.file_format)">{{ file.file_format }}</span>
                    <span v-if="file.has_lrc" class="text-[9px] font-semibold px-1 py-0.5 rounded bg-purple-100 dark:bg-purple-900/40 text-purple-600 dark:text-purple-400 shrink-0">LRC</span>
                  </div>
                  <p class="text-xs text-gray-500 dark:text-gray-400 truncate">{{ file.artist }}<span v-if="file.artist && file.album_title"> · </span>{{ file.album_title }}</p>
                  <div class="flex items-center gap-2 text-[10px] text-gray-400 mt-0.5">
                    <span v-if="file.track_no">{{ t('browser.trackNo', { n: file.track_no }) }}</span>
                    <span v-if="file.year">{{ file.year }}</span>
                    <span v-if="file.duration">{{ formatDuration(file.duration) }}</span>
                    <span v-if="file.bitrate">{{ file.bitrate }}k</span>
                  </div>
                </div>
                <button
                  class="shrink-0 w-8 h-8 flex items-center justify-center rounded-full text-gray-300 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-900/30 transition-colors"
                  :class="currentPlay?.path === file.path ? 'text-blue-500' : ''"
                  :title="t('browser.play')"
                  @click.stop="currentPlay = file"
                >{{ currentPlay?.path === file.path ? '⏸' : '▶' }}</button>
              </div>
            </div>
          </div>

          <!-- ── 데스크톱 테이블 뷰 (md 이상) ── -->
          <div v-if="browserStore.displayFiles.length > 0" class="hidden md:flex md:flex-col min-w-max">
          <table class="w-full min-w-[1400px] text-sm">
              <thead class="sticky top-0 bg-sky-500 dark:bg-sky-900 border-b border-sky-600 dark:border-sky-800 z-10">
                <tr class="text-xs text-white dark:text-sky-100 whitespace-nowrap select-none">
                  <th class="text-center px-2 py-2 font-semibold w-12 cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('disc_no')">{{ t('browser.colDisc') }}<span class="ml-0.5 opacity-70">{{ sortIcon('disc_no') }}</span></th>
                  <th class="text-center px-2 py-2 font-semibold w-12 cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('track_no')">{{ t('browser.colTrack') }}<span class="ml-0.5 opacity-70">{{ sortIcon('track_no') }}</span></th>
                  <th class="w-9 shrink-0"></th>
                  <th class="text-left px-2 py-2 font-semibold min-w-[160px] cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('title')">{{ $t('common.title') }}<span class="ml-0.5 opacity-70">{{ sortIcon('title') }}</span></th>
                  <th class="text-left px-3 py-2 font-semibold min-w-[110px] cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('artist')">{{ $t('common.artist') }}<span class="ml-0.5 opacity-70">{{ sortIcon('artist') }}</span></th>
                  <th class="text-left px-3 py-2 font-semibold min-w-[110px] cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('album_artist')">{{ t('browser.colAlbumArtist') }}<span class="ml-0.5 opacity-70">{{ sortIcon('album_artist') }}</span></th>
                  <th class="text-left px-3 py-2 font-semibold min-w-[110px] cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('album_title')">{{ $t('common.album') }}<span class="ml-0.5 opacity-70">{{ sortIcon('album_title') }}</span></th>
                  <th class="text-left px-3 py-2 font-semibold min-w-[80px] cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('genre')">{{ t('browser.colGenre') }}<span class="ml-0.5 opacity-70">{{ sortIcon('genre') }}</span></th>
                  <th class="text-center px-2 py-2 font-semibold w-14 cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('year')">{{ t('browser.colYear') }}<span class="ml-0.5 opacity-70">{{ sortIcon('year') }}</span></th>
                  <th class="text-left px-3 py-2 font-semibold min-w-[100px]">{{ t('browser.colComment') }}</th>
                  <th class="text-center px-2 py-2 font-semibold w-16 cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('file_format')">{{ t('browser.colCodec') }}<span class="ml-0.5 opacity-70">{{ sortIcon('file_format') }}</span></th>
                  <th class="text-center px-2 py-2 font-semibold w-12">LRC</th>
                  <th v-if="YOUTUBE_ENABLED" class="text-center px-2 py-2 font-semibold w-10">YT</th>
                  <th class="text-center px-2 py-2 font-semibold w-16">{{ t('browser.colTagVersion') }}</th>
                  <th class="text-center px-2 py-2 font-semibold w-20 cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('bitrate')">{{ t('browser.colBitrate') }}<span class="ml-0.5 opacity-70">{{ sortIcon('bitrate') }}</span></th>
                  <th class="text-center px-2 py-2 font-semibold w-20 cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('sample_rate')">{{ t('browser.colFrequency') }}<span class="ml-0.5 opacity-70">{{ sortIcon('sample_rate') }}</span></th>
                  <th class="text-center px-2 py-2 font-semibold w-16 cursor-pointer hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('duration')">{{ t('browser.colDuration') }}<span class="ml-0.5 opacity-70">{{ sortIcon('duration') }}</span></th>
                  <th class="text-left px-3 py-2 font-semibold min-w-[130px] cursor-pointer bg-sky-500 dark:bg-sky-900 hover:bg-sky-400 dark:hover:bg-sky-800 transition-colors" @click="sortByCol('modified_time')">{{ t('browser.colModified') }}<span class="ml-0.5 opacity-70">{{ sortIcon('modified_time') }}</span></th>
                </tr>
              </thead>
              <!-- 그룹 모드 (하위폴더 포함 로드) -->
              <template v-if="browserStore.displayGroups.length > 0">
                <tbody v-for="group in browserStore.displayGroups" :key="group.folder_path">
                  <tr class="bg-gray-50 dark:bg-gray-800/80 border-y border-gray-200 dark:border-gray-700/60 select-none">
                    <td :colspan="tableColspan" class="px-4 py-1.5">
                      <div class="flex items-center gap-2">
                        <span class="text-yellow-400 text-xs shrink-0">📁</span>
                        <span class="text-xs font-semibold text-gray-600 dark:text-gray-300">{{ group.relative_path || group.folder_name }}</span>
                        <span class="text-[10px] text-gray-400">{{ group.files.length }}곡</span>
                      </div>
                    </td>
                  </tr>
                  <tr
                    v-for="file in group.files"
                    :key="file.path"
                    class="group border-t border-gray-100 dark:border-gray-800 transition-colors"
                    :class="[
                      file.is_cue_track ? 'cursor-default' : 'cursor-pointer',
                      browserStore.selectedFile?.path === file.path
                        ? 'bg-blue-200 dark:bg-blue-800/60 border-l-2 border-blue-500 dark:border-blue-400'
                        : browserStore.checkedPaths.has(file.path)
                        ? 'bg-blue-100 dark:bg-blue-900/40 border-l-2 border-blue-400 dark:border-blue-500'
                        : file.is_cue_track
                        ? 'bg-gray-50/50 dark:bg-gray-800/20 border-l-2 border-transparent'
                        : 'hover:bg-gray-100 dark:hover:bg-gray-700/60 border-l-2 border-transparent'
                    ]"
                    @click="onRowClick(file, $event)"
                  >
                    <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ file.disc_no ?? '' }}</td>
                    <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ file.track_no ?? '' }}</td>
                    <td class="py-1 pl-2 shrink-0">
                      <div class="w-8 h-8 rounded overflow-hidden bg-gray-100 dark:bg-gray-800 flex items-center justify-center">
                        <img v-if="file.has_cover" :src="`/api/browse/file-cover?path=${encodeURIComponent(file.path)}`" class="w-full h-full object-cover" />
                        <span v-else class="text-gray-300 dark:text-gray-600 text-xs">🎵</span>
                      </div>
                    </td>
                    <td class="px-2 py-2 max-w-[200px]">
                      <div class="flex items-center gap-1.5">
                        <button
                          class="shrink-0 w-5 h-5 flex items-center justify-center rounded-full text-gray-300 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-900/30 transition-colors opacity-0 group-hover:opacity-100"
                          :class="currentPlay?.path === file.path ? '!opacity-100 text-blue-500' : ''"
                          :title="t('browser.play')"
                          @click.stop="currentPlay = file"
                        >{{ currentPlay?.path === file.path ? '⏸' : '▶' }}</button>
                        <p class="truncate text-gray-900 dark:text-white font-medium">{{ file.title || file.filename }}</p>
                        <span v-if="file.is_title_track" class="shrink-0 text-[9px] font-extrabold px-1.5 py-0.5 rounded bg-gradient-to-r from-orange-500 to-red-500 text-white leading-none">{{ t('browser.titleBadge') }}</span>
                      </div>
                    </td>
                    <td class="px-3 py-2 text-gray-600 dark:text-gray-400 max-w-[130px]"><p class="truncate">{{ file.artist }}</p></td>
                    <td class="px-3 py-2 text-gray-600 dark:text-gray-400 max-w-[130px]"><p class="truncate">{{ file.album_artist }}</p></td>
                    <td class="px-3 py-2 text-gray-600 dark:text-gray-400 max-w-[130px]"><p class="truncate">{{ file.album_title }}</p></td>
                    <td class="px-3 py-2 text-gray-500 dark:text-gray-400 text-xs max-w-[100px]"><p class="truncate">{{ file.genre }}</p></td>
                    <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ file.year ?? '' }}</td>
                    <td class="px-3 py-2 text-gray-500 dark:text-gray-400 text-xs max-w-[120px]"><p class="truncate">{{ file.comment }}</p></td>
                    <td class="px-2 py-2 text-center">
                      <div class="flex flex-col items-center gap-0.5">
                        <span v-if="file.file_format" class="text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded" :class="formatBadgeClass(file.file_format)">{{ file.file_format }}</span>
                        <span v-if="file.is_cue_track" class="text-[9px] font-semibold px-1 py-0.5 rounded bg-amber-100 dark:bg-amber-900/40 text-amber-600 dark:text-amber-400">CUE</span>
                      </div>
                    </td>
                    <td class="px-2 py-2 text-center">
                      <span v-if="file.has_lrc" class="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-purple-100 dark:bg-purple-900/40 text-purple-600 dark:text-purple-400">LRC</span>
                    </td>
                    <td v-if="YOUTUBE_ENABLED" class="px-2 py-2 text-center">
                      <div v-if="file.youtube_url" class="group/yt inline-flex items-center justify-center gap-0.5">
                        <button class="inline-flex items-center justify-center text-red-500 hover:text-red-600 opacity-70 hover:opacity-100 transition-opacity" :title="t('browser.ytWatch')" @click.stop="openYtDialog(file.youtube_url)">
                          <svg viewBox="0 0 24 24" fill="currentColor" class="w-3.5 h-3.5"><path d="M23.495 6.205a3.007 3.007 0 0 0-2.088-2.088c-1.87-.501-9.396-.501-9.396-.501s-7.507-.01-9.396.501A3.007 3.007 0 0 0 .527 6.205a31.247 31.247 0 0 0-.522 5.805 31.247 31.247 0 0 0 .522 5.783 3.007 3.007 0 0 0 2.088 2.088c1.868.502 9.396.502 9.396.502s7.506 0 9.396-.502a3.007 3.007 0 0 0 2.088-2.088 31.247 31.247 0 0 0 .5-5.783 31.247 31.247 0 0 0-.5-5.805zM9.609 15.601V8.408l6.264 3.602z"/></svg>
                        </button>
                        <button class="hidden group-hover/yt:flex items-center justify-center w-3.5 h-3.5 text-[9px] text-gray-300 hover:text-red-500 transition-colors leading-none" :title="t('browser.ytDeleteLink')" @click.stop="clearYoutubeUrl(file)">✕</button>
                      </div>
                    </td>
                    <td class="px-2 py-2 text-center text-gray-400 text-xs font-mono">{{ file.tag_version }}</td>
                    <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ file.bitrate ? `${file.bitrate}k` : '' }}</td>
                    <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ formatHz(file.sample_rate) }}</td>
                    <td class="px-2 py-2 text-center text-gray-400 text-xs font-mono">{{ formatDuration(file.duration) }}</td>
                    <td class="px-3 py-2 text-gray-400 text-xs font-mono whitespace-nowrap">{{ formatDateTime(file.modified_time) }}</td>
                  </tr>
                </tbody>
              </template>
              <!-- 단일 폴더 플랫 리스트 -->
              <tbody v-else>
                <tr
                  v-for="file in browserStore.displayFiles"
                  :key="file.path"
                  class="group border-t border-gray-100 dark:border-gray-800 transition-colors"
                  :class="[
                    file.is_cue_track ? 'cursor-default' : 'cursor-pointer',
                    browserStore.selectedFile?.path === file.path
                      ? 'bg-blue-200 dark:bg-blue-800/60 border-l-2 border-blue-500 dark:border-blue-400'
                      : browserStore.checkedPaths.has(file.path)
                      ? 'bg-blue-100 dark:bg-blue-900/40 border-l-2 border-blue-400 dark:border-blue-500'
                      : file.is_cue_track
                      ? 'bg-gray-50/50 dark:bg-gray-800/20 border-l-2 border-transparent'
                      : 'hover:bg-gray-100 dark:hover:bg-gray-700/60 border-l-2 border-transparent'
                  ]"
                  @click="onRowClick(file, $event)"
                >
                  <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ file.disc_no ?? '' }}</td>
                  <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ file.track_no ?? '' }}</td>
                  <td class="py-1 pl-2 shrink-0">
                    <div class="w-8 h-8 rounded overflow-hidden bg-gray-100 dark:bg-gray-800 flex items-center justify-center">
                      <img v-if="file.has_cover" :src="`/api/browse/file-cover?path=${encodeURIComponent(file.path)}`" class="w-full h-full object-cover" />
                      <span v-else class="text-gray-300 dark:text-gray-600 text-xs">🎵</span>
                    </div>
                  </td>
                  <td class="px-2 py-2 max-w-[200px]">
                    <div class="flex items-center gap-1.5">
                      <button
                        class="shrink-0 w-5 h-5 flex items-center justify-center rounded-full text-gray-300 hover:text-blue-500 hover:bg-blue-50 dark:hover:bg-blue-900/30 transition-colors opacity-0 group-hover:opacity-100"
                        :class="currentPlay?.path === file.path ? '!opacity-100 text-blue-500' : ''"
                        :title="t('browser.play')"
                        @click.stop="currentPlay = file"
                      >{{ currentPlay?.path === file.path ? '⏸' : '▶' }}</button>
                      <p class="truncate text-gray-900 dark:text-white font-medium">{{ file.title || file.filename }}</p>
                      <span v-if="file.is_title_track"
                        class="shrink-0 text-[9px] font-extrabold px-1.5 py-0.5 rounded
                               bg-gradient-to-r from-orange-500 to-red-500 text-white leading-none"
                      >{{ t('browser.titleBadge') }}</span>
                      <span v-if="file.auto_tag_status === 'no_match'"
                        class="shrink-0 text-[9px] font-semibold px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-900/40 text-amber-600 dark:text-amber-400 leading-none"
                        :title="t('filenameAutoTag.noMatchBadgeTitle')"
                      >{{ t('filenameAutoTag.noMatchBadge') }}</span>
                    </div>
                  </td>
                  <td class="px-3 py-2 text-gray-600 dark:text-gray-400 max-w-[130px]">
                    <p class="truncate">{{ file.artist }}</p>
                  </td>
                  <td class="px-3 py-2 text-gray-600 dark:text-gray-400 max-w-[130px]">
                    <p class="truncate">{{ file.album_artist }}</p>
                  </td>
                  <td class="px-3 py-2 text-gray-600 dark:text-gray-400 max-w-[130px]">
                    <p class="truncate">{{ file.album_title }}</p>
                  </td>
                  <td class="px-3 py-2 text-gray-500 dark:text-gray-400 text-xs max-w-[100px]">
                    <p class="truncate">{{ file.genre }}</p>
                  </td>
                  <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ file.year ?? '' }}</td>
                  <td class="px-3 py-2 text-gray-500 dark:text-gray-400 text-xs max-w-[120px]">
                    <p class="truncate">{{ file.comment }}</p>
                  </td>
                  <td class="px-2 py-2 text-center">
                    <div class="flex flex-col items-center gap-0.5">
                      <span v-if="file.file_format" class="text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded" :class="formatBadgeClass(file.file_format)">{{ file.file_format }}</span>
                      <span v-if="file.is_cue_track" class="text-[9px] font-semibold px-1 py-0.5 rounded bg-amber-100 dark:bg-amber-900/40 text-amber-600 dark:text-amber-400">CUE</span>
                    </div>
                  </td>
                  <td class="px-2 py-2 text-center">
                    <span v-if="file.has_lrc" class="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-purple-100 dark:bg-purple-900/40 text-purple-600 dark:text-purple-400">LRC</span>
                  </td>
                  <td v-if="YOUTUBE_ENABLED" class="px-2 py-2 text-center">
                    <div v-if="file.youtube_url" class="group/yt inline-flex items-center justify-center gap-0.5">
                      <button
                        class="inline-flex items-center justify-center text-red-500 hover:text-red-600 opacity-70 hover:opacity-100 transition-opacity"
                        :title="t('browser.ytWatch')"
                        @click.stop="openYtDialog(file.youtube_url)"
                      >
                        <svg viewBox="0 0 24 24" fill="currentColor" class="w-3.5 h-3.5"><path d="M23.495 6.205a3.007 3.007 0 0 0-2.088-2.088c-1.87-.501-9.396-.501-9.396-.501s-7.507-.01-9.396.501A3.007 3.007 0 0 0 .527 6.205a31.247 31.247 0 0 0-.522 5.805 31.247 31.247 0 0 0 .522 5.783 3.007 3.007 0 0 0 2.088 2.088c1.868.502 9.396.502 9.396.502s7.506 0 9.396-.502a3.007 3.007 0 0 0 2.088-2.088 31.247 31.247 0 0 0 .5-5.783 31.247 31.247 0 0 0-.5-5.805zM9.609 15.601V8.408l6.264 3.602z"/></svg>
                      </button>
                      <button
                        class="hidden group-hover/yt:flex items-center justify-center w-3.5 h-3.5 text-[9px] text-gray-300 hover:text-red-500 transition-colors leading-none"
                        :title="t('browser.ytDeleteLink')"
                        @click.stop="clearYoutubeUrl(file)"
                      >✕</button>
                    </div>
                  </td>
                  <td class="px-2 py-2 text-center text-gray-400 text-xs font-mono">{{ file.tag_version }}</td>
                  <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ file.bitrate ? `${file.bitrate}k` : '' }}</td>
                  <td class="px-2 py-2 text-center text-gray-400 text-xs">{{ formatHz(file.sample_rate) }}</td>
                  <td class="px-2 py-2 text-center text-gray-400 text-xs font-mono">{{ formatDuration(file.duration) }}</td>
                  <td class="px-3 py-2 text-gray-400 text-xs font-mono whitespace-nowrap">{{ formatDateTime(file.modified_time) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </div>

      <!-- 미니 플레이어 (다이얼로그) -->
      <MiniPlayer
        v-if="currentPlay"
        :file="currentPlay"
        @close="currentPlay = null"
      />

      <!-- Batch Tag Panel (right) -->
      <div
        v-if="showPanel === 'folder' || (showPanel && browserStore.files.length > 0)"
        class="w-full sm:w-80 lg:w-96 shrink-0 overflow-y-auto max-h-full"
      >
        <BatchTagPanel
          v-if="showPanel === 'tag'"
          :focus-spotify="false"
          @close="closePanel"
          @saved="onSaved"
          @search-tag="onPanelSearchTag"
        />
        <FolderInspectorPanel
          v-else-if="showPanel === 'folder'"
          @close="closePanel"
        />
      </div>
    </div>

    <!-- 모바일 이미지 뷰어 -->
    <Teleport v-if="showMobileImageModal && mobileImageFile" to="body">
      <div class="fixed inset-0 bg-black/85 z-[400] flex items-center justify-center p-4" @click.self="showMobileImageModal = false">
        <div class="relative max-w-full max-h-[90vh] flex flex-col items-center">
          <button class="absolute -top-8 right-0 text-white/70 hover:text-white text-sm" @click="showMobileImageModal = false">✕ {{ $t('common.close') }}</button>
          <img
            :src="`/api/browse/extra-file?path=${encodeURIComponent(mobileImageFile.path)}`"
            :alt="mobileImageFile.filename"
            class="max-w-full max-h-[80vh] object-contain rounded-lg shadow-2xl"
          />
          <p class="mt-2 text-white/60 text-xs">{{ mobileImageFile.filename }}</p>
        </div>
      </div>
    </Teleport>

    <!-- YouTube 영상 다이얼로그 -->
    <Teleport to="body">
      <div
        v-if="YOUTUBE_ENABLED && ytDialogVideoId"
        class="fixed inset-0 bg-black/80 z-[500] flex items-center justify-center p-4"
        @click.self="ytDialogVideoId = null"
      >
        <div class="relative w-full max-w-3xl">
          <button
            class="absolute -top-8 right-0 text-white/70 hover:text-white text-sm flex items-center gap-1"
            @click="ytDialogVideoId = null"
          >✕ {{ t('common.close') }}</button>
          <div class="relative w-full" style="padding-bottom: 56.25%;">
            <iframe
              :src="`https://www.youtube.com/embed/${ytDialogVideoId}?autoplay=1`"
              class="absolute inset-0 w-full h-full rounded-xl"
              frameborder="0"
              allow="autoplay; encrypted-media; picture-in-picture"
              allowfullscreen
            ></iframe>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 자동 태그 검색 다이얼로그 -->
    <SpotifySearchDialog
      v-if="showSpotifyDialog"
      :initial-providers="selectedAutoProviders"
      @close="onSpotifyDialogClose"
      @applied="onSpotifyDialogClose"
    />

    <!-- 파일명 자동태그 다이얼로그 (패널 내 단건 검색용 유지) -->
    <FilenameAutoTagDialog
      v-model="showFilenameAutoTagDialog"
      :files="filenameAutoTagFiles"
      :available-providers="availableProviders"
      @done="onFilenameAutoTagDone"
      @retry-files="onFilenameAutoTagRetry"
    />

    <!-- 통합 자동태그 다이얼로그 -->
    <AutoTagDialog
      v-model="showAutoTagDialog"
      :files="autoTagFiles"
      :folder-name="browserStore.selectedFolder?.name || ''"
      @done="onAutoTagDone"
    />

    <!-- 마법사 다이얼로그 -->
    <WizardDialog
      v-model="browserStore.wizardOpen"
      :available-providers="availableProviders"
      :current-step="wizardCurrentStep"
      :steps-done="wizardStepsDone"
      :step-status="wizardStepStatus"
      :step-progress="wizardStepProgress"
      :steps-results="wizardStepsResults"
      :waiting-next="wizardWaitingNext"
      :is-finished="wizardIsFinished"
      :phase="wizardPhase"
      :hidden="wizardHidden"
      @start="onWizardStart"
      @next-step="onWizardNext"
      @skip-step="onWizardSkip"
      @close="onWizardClose"
      @abort="onWizardAbort"
    />

    <!-- Pull to refresh indicator -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-150 ease-out"
        leave-active-class="transition duration-200 ease-in"
        enter-from-class="opacity-0 -translate-y-2"
        leave-to-class="opacity-0 -translate-y-2"
      >
        <div
          v-if="ptrBrowser.pulling.value || ptrBrowser.isRefreshing.value"
          class="fixed top-14 left-1/2 -translate-x-1/2 z-[400] flex items-center gap-2 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-200 text-xs font-medium px-4 py-2 rounded-full shadow-lg pointer-events-none"
        >
          <span v-if="ptrBrowser.isRefreshing.value" class="w-3.5 h-3.5 border-2 border-gray-300 border-t-blue-500 rounded-full animate-spin" />
          <span v-else-if="ptrBrowser.isReady.value">↑ {{ t('common.releaseToRefresh') }}</span>
          <span v-else>↓ {{ t('common.pullToRefresh') }}</span>
          <span v-if="ptrBrowser.isRefreshing.value">{{ t('common.refreshing') }}</span>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import BatchTagPanel from '../components/BatchTagPanel.vue'
import FileSortControl from '../components/FileSortControl.vue'
import FolderInspectorPanel from '../components/FolderInspectorPanel.vue'
import SpotifySearchDialog from '../components/SpotifySearchDialog.vue'
import RenameByTagsModal from '../components/RenameByTagsModal.vue'
import MoveToDestinationModal from '../components/MoveToDestinationModal.vue'
import MoveToLibraryModal from '../components/MoveToLibraryModal.vue'
// import AICoverModal from '../components/AICoverModal.vue' // AI 커버아트 (개발 중단)
import MiniPlayer from '../components/MiniPlayer.vue'
import WizardDialog from '../components/WizardDialog.vue'
import FilenameAutoTagDialog from '../components/FilenameAutoTagDialog.vue'
import AutoTagDialog from '../components/AutoTagDialog.vue'
import { useBrowserStore } from '../stores/browser.js'
import { useToastStore } from '../stores/toast.js'
import { useHistoryStore } from '../stores/history.js'
import { useJobStore } from '../stores/job.js'
import { configApi } from '../api/config.js'
import { browseApi, workspaceApi } from '../api/index.js'
import { downloadBlob } from '../utils/download.js'
import { usePullToRefresh } from '../composables/usePullToRefresh.js'

const { t, locale } = useI18n()
const router = useRouter()
// YouTube 검색/연동 기능 비활성화 (2026-11, 요청에 따라 사용 중지).
// 코드는 남겨두고 진입점만 막는다 — 되살리려면 이 값을 true 로.
const YOUTUBE_ENABLED = false
// 표 열 수 — YT 열을 빼면 18 → 17 이 된다. 그룹 머리글 colspan 이 어긋나면 줄이 깨진다.
const tableColspan = computed(() => (YOUTUBE_ENABLED ? 18 : 17))

const browserStore = useBrowserStore()
const toastStore = useToastStore()
const historyStore = useHistoryStore()
const jobStore = useJobStore()
const showPanel = ref(null)
const showSpotifyDialog = ref(false)
const currentPlay = ref(null)
const exportingHtml = ref(false)
// ── 모바일 이미지 뷰어 ────────────────────────────────────────
const showMobileImageModal = ref(false)
const mobileImageFile = ref(null)
// ── YouTube 다이얼로그 ────────────────────────────────────────
const ytDialogUrl = ref(null)

function ytVideoId(url) {
  if (!url) return null
  const m = url.match(/[?&]v=([^&#]+)/) || url.match(/youtu\.be\/([^?&#]+)/)
  return m?.[1] ?? null
}

const ytDialogVideoId = ref(null)

function openYtDialog(url) {
  if (!url) return
  // YouTube URL에서 video ID 추출
  const m = url.match(/(?:v=|youtu\.be\/|embed\/)([A-Za-z0-9_-]{11})/)
  if (m) {
    ytDialogVideoId.value = m[1]
  } else {
    window.open(url, '_blank', 'noopener,noreferrer')
  }
}

// ── YouTube MV 자동 검색 ────────────────────────────────────
const _currentFolderPath = computed(() => browserStore.selectedFolder?.path || '')
const _ytBrowserJob = computed(() =>
  jobStore.youtubeJob?.routePath === '/browser' && jobStore.youtubeJob?.folderPath === _currentFolderPath.value
    ? jobStore.youtubeJob : null
)
const searchingYoutube = computed(() => !!_ytBrowserJob.value?.running)
const ytProgress = computed(() => _ytBrowserJob.value || {})
const ytResults = computed(() => _ytBrowserJob.value?.results || [])

async function startYoutubeSearch() {
  const allFiles = browserStore.files.filter(f => f.scanned !== false)
  const targets = browserStore.checkedPaths.size > 0
    ? allFiles.filter(f => browserStore.checkedPaths.has(f.path))
    : browserStore.selectedFile
      ? allFiles.filter(f => f.path === browserStore.selectedFile.path)
      : allFiles
  if (!targets.length) { toastStore.info(t('browser.ytNoFiles')); return }
  if (!await toastStore.confirm(t('browser.ytConfirm', { n: targets.length }))) return

  const folderPath = browserStore.selectedFolder?.path || ''
  const folderName = browserStore.selectedFolder?.name || ''
  // 백그라운드 실행 (await 없음 - 다른 페이지 이동해도 계속 실행)
  jobStore.startYoutubeJob({ files: targets, routePath: '/browser', routeLabel: folderName, folderPath })
}

async function clearYoutubeUrl(file) {
  try {
    await browseApi.setTrackInfo({ path: file.path, youtube_url: null, is_title_track: !!file.is_title_track })
    browserStore.updateFiles([file.path], { youtube_url: null })
  } catch {
    toastStore.info(t('browser.ytDeleteFailed'))
  }
}

// App.vue 등에서 wizardOpen을 true로 세팅하면 마법사 열림
// wizardPendingPreset이 설정된 경우 해당 프리셋으로 즉시 실행
watch(() => browserStore.wizardOpen, (v) => {
  if (v) {
    const preset = browserStore.wizardPendingPreset
    browserStore.wizardPendingPreset = null
    if (preset) {
      // 프리셋으로 즉시 실행
      const presetSteps = preset.steps || []
      const resolved = []
      for (const s of presetSteps) {
        const def = WIZARD_DEFAULT_STEPS_BROWSER.find(d => d.id === s.id)
        if (def) {
          const providerKeys = Array.isArray(s.providerKeys) ? s.providerKeys : (s.providerKey ? [s.providerKey] : [])
          const lrcSources = Array.isArray(s.lrcSources) ? s.lrcSources : (s.lrcSource ? [s.lrcSource] : ['alsong'])
          resolved.push({ ...def, enabled: s.enabled ?? true, providerKeys, lrcSources, renamePattern: s.renamePattern ?? def.renamePattern })
        }
      }
      for (const def of WIZARD_DEFAULT_STEPS_BROWSER) {
        if (!resolved.find(r => r.id === def.id)) resolved.push({ ...def })
      }
      const enabledSteps = resolved.filter(s => s.enabled !== false)
      if (enabledSteps.length) onWizardStart(enabledSteps)
    }
  } else {
    wizardPhase.value = 'setup'
  }
})

// 폴더 변경 시 패널·선택 초기화
watch(() => browserStore.selectedFolder, () => {
  showPanel.value = null
  currentPlay.value = null
  // 완료된 작업은 다른 폴더로 이동 시 클리어 (진행 중인 작업은 백그라운드 유지)
  if (jobStore.youtubeJob?.done) jobStore.clearYoutubeJob()
  if (jobStore.lrcJob?.done) jobStore.clearLrcJob()
  browserStore.mobileMenuOpen = false
  showLrcDialog.value = false
  mobileSelectMode.value = false
})

// ── 툴바 Teleport 준비 (DOM 커밋 이후에만 활성화) ──
const toolbarReady = ref(false)

// ── 자동 태그 드롭다운 (마법사/패널용 레거시) ──────────
const showAutoTagMenu = ref(false)
const autoTagRef = ref(null)
const selectedAutoProviders = ref([])
const availableProviders = ref([])

const PROVIDER_META = {
  spotify:               { label: 'Spotify',               logo: '/logo/spotify.jpg' },
  bugs:                  { label: 'Bugs',                  logo: '/logo/bugs.jpg' },
  melon:                 { label: 'Melon',                 logo: '/logo/melon.jpg' },
  apple_music:           { label: 'Apple Music',           logo: '/logo/apple%20music.jpg' },
  apple_music_classical: { label: 'Apple Music Classical', logo: '/logo/Apple%20Music%20Classical.jpg' },
  discogs:               { label: 'Discogs',               logo: '/logo/discogs.svg' },
  musicbrainz:           { label: 'MusicBrainz',           logo: '/logo/musicbrainz.svg' },
}

async function loadProviders() {
  try {
    const { data } = await configApi.get()
    const c = data.config
    const enabled = {
      // 백엔드(_spotify_enabled)와 같은 규칙: 활성화 + Client ID/Secret 이 둘 다 있어야 한다.
      // 플래그만 보면 키가 없어도 소스 목록에 떠서, 골라도 조용히 결과가 비었다.
      spotify:               (c.spotify_enabled?.value ?? 'true') === 'true'
                             && !!(c.spotify_client_id?.value) && !!(c.spotify_client_secret?.value),
      bugs:                  (c.bugs_enabled?.value ?? 'true') === 'true',
      melon:                 (c.melon_enabled?.value ?? 'true') === 'true',
      apple_music:           c.apple_music_enabled?.value === 'true',
      apple_music_classical: c.apple_music_classical_enabled?.value === 'true',
      discogs: c.discogs_enabled?.value === 'true',
      musicbrainz: c.musicbrainz_enabled?.value === 'true',
    }
    availableProviders.value = Object.entries(enabled)
      .filter(([, v]) => v)
      .map(([k]) => ({ key: k, ...PROVIDER_META[k] }))
  } catch {
    availableProviders.value = [
      { key: 'spotify', ...PROVIDER_META.spotify },
      { key: 'bugs',    ...PROVIDER_META.bugs },
    ]
  }
}

// ── 통합 자동태그 다이얼로그 ──────────────────────────
const showAutoTagDialog = ref(false)
const autoTagFiles = ref([])

function openAutoTagDialog() {
  autoTagFiles.value = browserStore.checkedPaths.size > 0
    ? browserStore.checkedFiles
    : [...browserStore.files]
  showAutoTagDialog.value = true
}

async function loadAllSubfolderFiles() {
  const f = browserStore.selectedFolder
  if (!f) return
  await browserStore.loadRecursiveFiles(f.path)
}

async function onAutoTagDone() {
  const folderPath = browserStore.selectedFolder?.path
  if (folderPath) {
    await browserStore.reloadCurrent(folderPath)
  }
}

// ── 파일명 자동태그 (패널 내 단건 검색용) ───────────────
const showFilenameAutoTagDialog = ref(false)
const filenameAutoTagFiles = ref([])

// 태그편집 패널의 🏷 버튼 → 선택된 파일만으로 파일명 자동태그 실행
function onPanelSearchTag(paths) {
  const targetFiles = paths?.length
    ? browserStore.files.filter(f => paths.includes(f.path))
    : browserStore.selectedFile
      ? [browserStore.selectedFile]
      : []
  if (!targetFiles.length) return
  filenameAutoTagFiles.value = targetFiles
  showFilenameAutoTagDialog.value = true
}

async function onFilenameAutoTagDone() {
  const folderPath = browserStore.selectedFolder?.path
  if (folderPath) {
    await browserStore.reloadCurrent(folderPath)
  }
}

function onFilenameAutoTagRetry(paths) {
  filenameAutoTagFiles.value = browserStore.files.filter(f => paths.includes(f.path))
}

function openAutoTagSearch(providerKey) {
  selectedAutoProviders.value = [providerKey]
  showSpotifyDialog.value = true
}

function onClickOutside(e) {
  if (autoTagRef.value && !autoTagRef.value.contains(e.target)) {
    showAutoTagMenu.value = false
  }
}

// ── 드래그 다중 선택 ────────────────────────────────
const tableContainerRef = ref(null)
const ptrBrowser = usePullToRefresh(tableContainerRef, forceReload)
const dragState = ref(null)    // { startX, startY, curX, curY }
const dragActive = ref(false)  // 실제 드래그 중 (4px 이상 이동)
const didDrag = ref(false)     // 드래그 완료 직후 클릭 이벤트 무시용

const dragOverlayStyle = computed(() => {
  if (!dragActive.value || !dragState.value) return {}
  const { startX, startY, curX, curY } = dragState.value
  return {
    left:   Math.min(startX, curX) + 'px',
    top:    Math.min(startY, curY) + 'px',
    width:  Math.abs(curX - startX) + 'px',
    height: Math.abs(curY - startY) + 'px',
  }
})

function getContentCoords(e) {
  const c = tableContainerRef.value
  const r = c.getBoundingClientRect()
  return {
    x: e.clientX - r.left + c.scrollLeft,
    y: e.clientY - r.top  + c.scrollTop,
  }
}

function onTableMouseDown(e) {
  if (e.button !== 0) return
  if (e.target.closest('button, a, audio, select, input')) return
  const { x, y } = getContentCoords(e)
  dragState.value = { startX: x, startY: y, curX: x, curY: y }
  dragActive.value = false
  document.addEventListener('mousemove', onDragMove)
  document.addEventListener('mouseup', onDragEnd)
}

function onDragMove(e) {
  if (!dragState.value) return
  const { x, y } = getContentCoords(e)
  dragState.value = { ...dragState.value, curX: x, curY: y }
  if (!dragActive.value &&
      (Math.abs(x - dragState.value.startX) > 4 || Math.abs(y - dragState.value.startY) > 4)) {
    dragActive.value = true
  }
  if (dragActive.value) updateDragSelection()
}

function updateDragSelection() {
  const { startY, curY } = dragState.value
  const y1 = Math.min(startY, curY)
  const y2 = Math.max(startY, curY)
  const container = tableContainerRef.value
  const cRect = container.getBoundingClientRect()
  const scrollTop = container.scrollTop
  const rows = container.querySelectorAll('tbody tr')
  const newChecked = new Set()
  rows.forEach((row, idx) => {
    const rRect = row.getBoundingClientRect()
    const rowTop    = rRect.top    - cRect.top + scrollTop
    const rowBottom = rRect.bottom - cRect.top + scrollTop
    if (rowBottom > y1 && rowTop < y2) {
      const file = browserStore.displayFiles[idx]
      if (file) newChecked.add(file.path)
    }
  })
  browserStore.setCheckedPaths(newChecked)
}

function onDragEnd() {
  document.removeEventListener('mousemove', onDragMove)
  document.removeEventListener('mouseup', onDragEnd)
  if (dragActive.value) {
    didDrag.value = true
    if (browserStore.checkedPaths.size > 0) {
      browserStore.selectFile(null)
      showPanel.value = 'tag'
    }
  }
  dragActive.value = false
  dragState.value = null
}

function _onKeyDown(e) {
  if (e.key === 'Escape' && ytDialogVideoId.value) {
    ytDialogVideoId.value = null
    e.stopPropagation()
  }
}

onMounted(async () => {
  toolbarReady.value = true
  await loadProviders()
  await loadLrcConfig()
  document.addEventListener('click', onClickOutside, true)
  document.addEventListener('click', onClickOutsideWizardMenu, true)
  document.addEventListener('keydown', _onKeyDown, true)
})
onUnmounted(() => {
  document.removeEventListener('click', onClickOutside, true)
  document.removeEventListener('click', onClickOutsideWizardMenu, true)
  document.removeEventListener('keydown', _onKeyDown, true)
  document.removeEventListener('mousemove', onDragMove)
  document.removeEventListener('mouseup', onDragEnd)
})

// ────────────────────────────────────────────────────
function formatBadgeClass(fmt) {
  const map = {
    mp3:  'bg-orange-100 dark:bg-orange-900/40 text-orange-600 dark:text-orange-400',
    flac: 'bg-blue-100 dark:bg-blue-900/40 text-blue-600 dark:text-blue-400',
    m4a:  'bg-purple-100 dark:bg-purple-900/40 text-purple-600 dark:text-purple-400',
    ogg:  'bg-green-100 dark:bg-green-900/40 text-green-600 dark:text-green-400',
    aac:  'bg-teal-100 dark:bg-teal-900/40 text-teal-600 dark:text-teal-400',
  }
  return map[(fmt || '').toLowerCase()] || 'bg-gray-100 dark:bg-gray-800 text-gray-500 dark:text-gray-400'
}


function formatDuration(sec) {
  if (!sec) return ''
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${String(s).padStart(2, '0')}`
}

function formatHz(hz) {
  if (!hz) return ''
  const k = hz / 1000
  return `${Number.isInteger(k) ? k : k.toFixed(1)}kHz`
}

function formatDateTime(ts) {
  if (!ts) return ''
  const d = new Date(ts * 1000)
  const yyyy = d.getFullYear()
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const dd = String(d.getDate()).padStart(2, '0')
  const hh = String(d.getHours()).padStart(2, '0')
  const mi = String(d.getMinutes()).padStart(2, '0')
  const ss = String(d.getSeconds()).padStart(2, '0')
  return `${yyyy}-${mm}-${dd} ${hh}:${mi}:${ss}`
}

// ── 브레드크럼 영역 레이블 / 상대경로 ────────────────────────────────
const breadcrumbAreaLabel = computed(() => {
  if (browserStore.currentArea === 'workspace') return t('sidebar.workspaceSection')
  if (browserStore.currentArea === 'library') return t('sidebar.librarySection')
  return browserStore.breadcrumb[0]?.name || ''
})

function crumbRelPath(idx) {
  const crumbs = browserStore.breadcrumb
  const root = crumbs[0]
  const item = crumbs[idx]
  if (!root || root.path === item.path) return ''
  const rootPath = root.path.endsWith('/') ? root.path : root.path + '/'
  return item.path.startsWith(rootPath) ? item.path.slice(rootPath.length) : item.path
}

function navigateToCrumb(crumb, index) {
  // 올라간 폴더의 목록에 실제로 보일 항목은 "경로상 바로 다음 칸"이다.
  // 라이브러리 > 아이유 > 05집 에서 '라이브러리'를 누르면 목록에 뜨는 건 '아이유'다.
  const camefrom = browserStore.breadcrumb[index + 1]?.path || null
  const newCrumb = browserStore.breadcrumb.slice(0, index + 1)
  browserStore.selectFolder({ name: crumb.name, path: crumb.path }, newCrumb)
  // selectFolder 가 상태를 비우므로 반드시 그 뒤에 설정한다
  browserStore.highlightFolderPath = camefrom
}

function onRowClick(file) {
  if (didDrag.value) { didDrag.value = false; return }
  if (file.is_cue_track) return  // CUE 가상 트랙은 태그 편집 불가
  browserStore.setCheckedPaths(new Set())
  browserStore.selectFile(file)
  showPanel.value = 'tag'
}


// ── 모바일 롱프레스 다중 선택 ────────────────────────────────
const mobileSelectMode = ref(false)
let _longPressTimer = null
let _longPressMoved = false

function onMobileTouchStart(file) {
  _longPressMoved = false
  _longPressTimer = setTimeout(() => {
    if (_longPressMoved) return
    // 진동 피드백 (지원하는 기기만)
    navigator.vibrate?.(50)
    mobileSelectMode.value = true
    browserStore.setCheckedPaths(new Set())
    browserStore.selectFile(null)
    showPanel.value = null
    browserStore.toggleCheck(file)
  }, 500)
}

function onMobileTouchEnd() {
  clearTimeout(_longPressTimer)
}

function onMobileTouchMove() {
  _longPressMoved = true
  clearTimeout(_longPressTimer)
}

function onMobileCardClick(file) {
  if (mobileSelectMode.value) {
    browserStore.toggleCheck(file)
    // 모두 해제되면 선택 모드 종료
    if (browserStore.checkedPaths.size === 0) {
      mobileSelectMode.value = false
      showPanel.value = null
    } else {
      showPanel.value = 'tag'
    }
  } else {
    onRowClick(file)
  }
}

// 외부에서 checkedPaths가 비워지면 선택 모드 종료 (툴바 ✕ 버튼 등)
watch(() => browserStore.checkedPaths.size, (size) => {
  if (size === 0 && mobileSelectMode.value) {
    mobileSelectMode.value = false
  }
})

function closePanel() {
  showPanel.value = null
  browserStore.selectFile(null)
  browserStore.setCheckedPaths(new Set())
}

function openBatchPanel(mode) {
  showPanel.value = showPanel.value === mode ? null : mode
}

function toggleSelectAll() {
  if (browserStore.checkedPaths.size > 0) {
    // 하나라도 선택돼 있으면 전체 해제
    browserStore.setCheckedPaths(new Set())
    browserStore.selectFile(null)
    showPanel.value = null
  } else {
    // 아무것도 선택 안 됐으면 전체 선택
    const all = browserStore.displayFiles.map(f => f.path)
    browserStore.setCheckedPaths(new Set(all))
    browserStore.selectFile(null)
    showPanel.value = 'tag'
  }
}

async function onSaved() {
  const path = browserStore.selectedFolder?.path
  if (!path) return
  const prevSelectedPath = browserStore.selectedFile?.path
  await browserStore.reloadCurrent(path)
  // 저장 후 선택 파일 복원 — loadFiles가 selectedFile을 null로 초기화하기 때문
  if (prevSelectedPath) {
    const file = browserStore.files.find(f => f.path === prevSelectedPath)
    if (file) browserStore.selectFile(file)
  }
}

// 하위 폴더 수정일 표시 (백엔드는 epoch seconds 로 준다)
function formatFolderTime(ts) {
  if (!ts) return ''
  const d = new Date(ts * 1000)
  if (isNaN(d.getTime())) return ''
  const p2 = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())} ${p2(d.getHours())}:${p2(d.getMinutes())}`
}

function enterSubfolder(folder) {
  browserStore.selectFolder({ name: folder.name, path: folder.path })
}

async function exportFolderHtml() {
  const path = browserStore.selectedFolder?.path
  if (!path || exportingHtml.value) return
  if (!await toastStore.confirm(t('browser.exportHtmlConfirm'))) return
  exportingHtml.value = true
  try {
    const { data } = await browseApi.exportFolderHtml(path, locale.value)
    toastStore.success(t('browser.htmlSaved', { filename: data.filename }))
    // 파일 목록 새로고침 (그룹 모드면 재귀 로드, 아니면 일반 로드)
    await _reloadAfterJob(path)
  } catch (e) {
    toastStore.error(t('browser.exportHtmlError'))
  } finally {
    exportingHtml.value = false
  }
}

function forceReload() {
  const path = browserStore.selectedFolder?.path
  if (!path) return
  browserStore.reloadCurrent(path)
}

// 강조된 폴더(브레드크럼으로 올라오며 내려왔던 곳)를 화면 안으로 스크롤.
// 목록이 비동기로 채워지므로 경로와 목록 양쪽을 지켜본다.
watch(
  () => [browserStore.highlightFolderPath, browserStore.sortedSubfolders.length],
  async ([path, n]) => {
    if (!path || !n) return
    await nextTick()
    const el = document.querySelector(`[data-folder-path="${CSS.escape(path)}"]`)
    if (el) el.scrollIntoView({ block: 'center', behavior: 'smooth' })
  },
  { flush: 'post' },
)

// ── 헤더 클릭 정렬 ──────────────────────────────────────────
function sortByCol(key) {
  browserStore.setSort(key)
}

function sortIcon(key) {
  if (browserStore.sortKey !== key) return '↕'
  return browserStore.sortOrder === 'asc' ? '↑' : '↓'
}

// ── LRC 가져오기 ──────────────────────────────────────────
const showLrcDialog = ref(false)
const _lrcBrowserJob = computed(() =>
  jobStore.lrcJob?.routePath === '/browser' && jobStore.lrcJob?.folderPath === _currentFolderPath.value
    ? jobStore.lrcJob : null
)
const fetchingLyrics = computed(() => !!_lrcBrowserJob.value?.running)
const lrcProgress = computed(() => _lrcBrowserJob.value || {})

// LRC 설정 (sourceLabel 표시용)
const lrcPrimarySource = ref('alsong')
async function loadLrcConfig() {
  try {
    const { data } = await configApi.getAll()
    const c = data.config || {}
    lrcPrimarySource.value = c.lrc_primary_source?.value ?? 'alsong'
  } catch { /* ignore */ }
}

// ── 폴더 이동 ─────────────────────────────────────────────
const showMoveModal = ref(false)
const showMoveToLibraryModal = ref(false)

// library 경로 환경 (Docker: /app/data/library, 환경변수 없으면 그에 준하는 경로)
// 브라우저에서는 정확한 경로를 알 수 없으므로, 브레드크럼 depth == 1 (루트 직속)인지로 판단
const isLibrarySubfolder = computed(() => {
  if (!browserStore.selectedFolder) return false
  // 브레드크럼이 루트 1개 + 현재 폴더로 구성 (depth 1: library 바로 아래)
  return browserStore.breadcrumb.length === 2
})

async function onMoved(result) {
  showMoveModal.value = false
  toastStore.success(t('browser.moveFolder.success', { path: result.dest }))
  // 라이브러리 루트로 돌아가기
  const roots = browserStore.breadcrumb
  if (roots.length > 0) {
    const rootCrumb = roots[0]
    browserStore.selectFolder({ name: rootCrumb.name, path: rootCrumb.path }, [rootCrumb])
  }
}

async function onMovedToLibrary(result) {
  showMoveToLibraryModal.value = false
  toastStore.success(t('browser.moveToLibrary.success', { path: result.dest }))
  // 이동 후 작업공간 루트로 돌아가 새로고침
  try {
    const { data } = await workspaceApi.workspaceRoots()
    if (data.roots?.length > 0) {
      const root = data.roots[0]
      browserStore.invalidateFilesCache(root.path)
      browserStore.selectFolder({ name: root.name, path: root.path }, [{ name: root.name, path: root.path }], 'workspace')
    } else {
      browserStore.selectFolder(null, [], 'workspace')
    }
  } catch {
    browserStore.selectFolder(null, [], 'workspace')
  }
}

// ── AI 커버아트 생성 (개발 중단) ─────────────────────────
// const showAICoverModal = ref(false)
//
// function onAICoverApplied() {
//   const path = browserStore.selectedFolder?.path
//   if (path) {
//     browserStore.invalidateFilesCache(path)
//     browserStore.loadFiles(path, true)
//   }
// }

// ── 태그 기반 파일명 변경 ─────────────────────────────────
const showRenameModal = ref(false)

const renameTargetFiles = computed(() => {
  const files = browserStore.checkedPaths.size > 0
    ? browserStore.files.filter(f => browserStore.checkedPaths.has(f.path))
    : browserStore.files
  return files.map(f => {
    const ext = f.path.includes('.') ? f.path.split('.').pop() : ''
    const filename = f.path.split('/').pop()
    const stem = ext ? filename.slice(0, -(ext.length + 1)) : filename
    return {
      path: f.path,
      title: f.title,
      artist: f.artist,
      album_artist: f.album_artist,
      album_title: f.album_title,
      track_no: f.track_no,
      total_tracks: f.total_tracks,
      disc_no: f.disc_no,
      year: f.year,
      genre: f.genre,
      label: f.label,
      file_format: f.file_format,
      bitrate: f.bitrate,
      _filename: stem,
      _ext: ext,
    }
  })
})

async function onRenamed(result) {
  showRenameModal.value = false
  const ok = result?.success ?? 0
  const fail = result?.failed ?? 0
  fail ? toastStore.info(t('browser.renameWithFail', { ok, fail })) : toastStore.success(t('browser.renameSuccess', { ok }))
  // 폴더 캐시 무효화 후 새로고침 (사이드바 파일목록 포함)
  const path = browserStore.selectedFolder?.path
  if (path) {
    await browserStore.reloadCurrent(path)
    // 선택 체크 초기화
    browserStore.setCheckedPaths(new Set())
  }
}

async function startFetchLyrics(source) {
  showLrcDialog.value = false
  if (jobStore.lrcJob?.running) return

  const allFiles = browserStore.files
  const targetFiles = browserStore.checkedPaths.size > 0
    ? allFiles.filter(f => browserStore.checkedPaths.has(f.path))
    : browserStore.selectedFile
      ? allFiles.filter(f => f.path === browserStore.selectedFile.path)
      : allFiles
  if (!targetFiles.length) return

  const sourceLabel = source === 'alsong' ? '알송' : source === 'bugs' ? 'Bugs' : 'LRCLIB'
  const folderPath = browserStore.selectedFolder?.path || ''
  const folderName = browserStore.selectedFolder?.name || ''
  // 백그라운드 실행 (await 없음 - 다른 페이지 이동해도 계속 실행)
  jobStore.startLrcJob({ files: targetFiles, source, apiMode: 'browser', routePath: '/browser', routeLabel: folderName, folderPath, sourceLabel })
}

// ── 마법사 ────────────────────────────────────────────────────
const wizardPhase = ref('setup')        // 'setup' | 'running'
const wizardSteps = ref([])             // 실행할 단계 배열
const wizardCurrentStep = ref(-1)
const wizardStepsDone = ref([])
const wizardStepStatus = ref('')
const wizardStepProgress = ref(null)    // 현재 단계 실시간 진행 { type, current, total, ... }
const wizardStepsResults = ref([])      // 완료된 단계별 최종 결과
const wizardHidden = ref(false)         // SpotifyDialog 열릴 때 마법사 숨김
const wizardWaitingNext = ref(false)
const wizardIsFinished = ref(false)
const wizardAborted = ref(false)        // X 클릭 시 중단 플래그

// 마법사 프리셋 드롭다운
const WIZARD_STEPS_KEY = 'eztag-wizard-steps'

const wizardMenuRef = ref(null)
const showWizardMenu = ref(false)

const wizardSavedPresets = ref([])

async function refreshWizardPresets() {
  try {
    const { data } = await configApi.getWizardPresets()
    wizardSavedPresets.value = Array.isArray(data.presets) ? data.presets : []
  } catch { wizardSavedPresets.value = [] }
}

function dropdownPos(refEl) {
  if (!refEl.value) return {}
  const rect = refEl.value.getBoundingClientRect()
  return { left: rect.left + 'px', top: (rect.bottom + 4) + 'px' }
}

const wizardMenuPos = computed(() => showWizardMenu.value ? dropdownPos(wizardMenuRef) : {})

async function toggleWizardMenu() {
  if (!showWizardMenu.value) await refreshWizardPresets()
  showWizardMenu.value = !showWizardMenu.value
}

function openWizardSetup() {
  showWizardMenu.value = false
  router.push('/settings?tab=wizard')
}

const WIZARD_DEFAULT_STEPS_BROWSER = [
  { id: 'autoTag',   icon: '🏷️', providerKeys: [], enabled: true },
  { id: 'lrc',       icon: '🎵',  lrcSources: ['alsong'], enabled: true },
  // { id: 'youtube', icon: '▶️', enabled: true },  // YouTube 기능 비활성화
  { id: 'rename',    icon: '🔤',  renamePattern: '', enabled: true },
  { id: 'albumCard', icon: '🎴',  enabled: true },
]

function openWizardWithPreset(preset) {
  showWizardMenu.value = false
  // 프리셋의 steps를 enabled된 것만 필터링하여 실행
  const presetSteps = preset.steps || []
  const resolved = []
  for (const s of presetSteps) {
    const def = WIZARD_DEFAULT_STEPS_BROWSER.find(d => d.id === s.id)
    if (def) {
      const providerKeys = Array.isArray(s.providerKeys) ? s.providerKeys : (s.providerKey ? [s.providerKey] : [])
      const lrcSources = Array.isArray(s.lrcSources) ? s.lrcSources : (s.lrcSource ? [s.lrcSource] : ['alsong'])
      resolved.push({ ...def, enabled: s.enabled ?? true, providerKeys, lrcSources, renamePattern: s.renamePattern ?? def.renamePattern })
    }
  }
  for (const def of WIZARD_DEFAULT_STEPS_BROWSER) {
    if (!resolved.find(r => r.id === def.id)) resolved.push({ ...def })
  }
  const enabledSteps = resolved.filter(s => s.enabled !== false)
  if (!enabledSteps.length) return
  onWizardStart(enabledSteps)
  browserStore.wizardOpen = true
}

function onClickOutsideWizardMenu(e) {
  if (wizardMenuRef.value && !wizardMenuRef.value.contains(e.target)) {
    showWizardMenu.value = false
  }
}

// SpotifySearchDialog가 닫힐 때 마법사 '다음 단계' 처리
let _wizardSpotifyResolve = null
function onSpotifyDialogClose() {
  showSpotifyDialog.value = false
  wizardHidden.value = false
  if (_wizardSpotifyResolve) {
    const fn = _wizardSpotifyResolve
    _wizardSpotifyResolve = null
    _wizardCurrentResolve = null
    fn()
  }
}

// RenameByTagsModal 완료 시 마법사 '다음 단계' 처리
let _wizardRenameResolve = null
async function onRenameForWizard(result) {
  await onRenamed(result)
  if (_wizardRenameResolve) {
    const fn = _wizardRenameResolve
    _wizardRenameResolve = null
    _wizardCurrentResolve = null
    fn()
  }
}

// 마법사 대기 버튼 클릭 → 다음 단계 진행
function onWizardNext() {
  wizardWaitingNext.value = false
}

// 마법사 현재 단계 건너뛰기
let _wizardCurrentResolve = null
function onWizardSkip() {
  if (showSpotifyDialog.value) {
    showSpotifyDialog.value = false
    wizardHidden.value = false
    _wizardSpotifyResolve = null
  }
  if (showRenameModal.value) {
    showRenameModal.value = false
    _wizardRenameResolve = null
  }
  wizardWaitingNext.value = false
  if (_wizardCurrentResolve) {
    const fn = _wizardCurrentResolve
    _wizardCurrentResolve = null
    fn()
  }
}

function _stopWizardJobs() {
  // 백그라운드 작업 강제 중단
  if (jobStore.lrcJob?.running) jobStore.cancelLrcJob()
  if (jobStore.youtubeJob?.running) jobStore.cancelYoutubeJob()
  // 대기 중인 Promise 해소 (루프 탈출)
  _wizardCurrentResolve?.()
  _wizardCurrentResolve = null
  _wizardSpotifyResolve = null
  _wizardRenameResolve = null
}

function onWizardAbort() {
  wizardAborted.value = true
  _stopWizardJobs()
  // SpotifyDialog / RenameModal 닫기
  showSpotifyDialog.value = false
  showRenameModal.value = false
  onWizardClose()
}

function onWizardClose() {
  browserStore.wizardOpen = false
  wizardPhase.value = 'setup'
  wizardCurrentStep.value = -1
  wizardStepsDone.value = []
  wizardStepStatus.value = ''
  wizardWaitingNext.value = false
  wizardIsFinished.value = false
  wizardHidden.value = false
  _wizardSpotifyResolve = null
  _wizardRenameResolve = null
  _wizardCurrentResolve = null
}

function onWizardStart(steps) {
  wizardAborted.value = false
  wizardSteps.value = steps
  wizardStepsDone.value = steps.map(() => false)
  wizardStepsResults.value = steps.map(() => null)
  wizardStepProgress.value = null
  wizardCurrentStep.value = 0
  wizardPhase.value = 'running'
  wizardWaitingNext.value = false
  wizardIsFinished.value = false
  runWizard()
}

async function runWizard() {
  const SOURCE_LABELS = { alsong: '알송', bugs: 'Bugs', lrclib: 'LRCLIB' }

  for (let i = 0; i < wizardSteps.value.length; i++) {
    if (wizardAborted.value) break

    wizardCurrentStep.value = i
    wizardWaitingNext.value = false
    wizardStepStatus.value = ''
    wizardStepProgress.value = null
    const step = wizardSteps.value[i]

    if (step.id === 'autoTag') {
      // 인터랙티브: SpotifySearchDialog 열기 → 닫힐 때까지 대기 (마법사 다이얼로그 숨김)
      wizardStepStatus.value = t('wizard.statusRunning')
      const providerKeys = (step.providerKeys && step.providerKeys.length > 0)
        ? step.providerKeys
        : [availableProviders.value[0]?.key ?? 'spotify']
      selectedAutoProviders.value = providerKeys
      wizardHidden.value = true
      showSpotifyDialog.value = true
      await new Promise(resolve => { _wizardSpotifyResolve = resolve; _wizardCurrentResolve = resolve })
      _wizardCurrentResolve = null

    } else if (step.id === 'lrc') {
      // 자동: LRC 백그라운드 작업 → 선택한 소스 순서대로 순차 실행
      const sources = (step.lrcSources && step.lrcSources.length > 0) ? step.lrcSources : ['alsong']
      const folderPath = browserStore.selectedFolder?.path || ''
      const folderName = browserStore.selectedFolder?.name || ''
      const cumulativeResult = { type: 'lrc', ok: 0, notFound: 0, noSync: 0, errors: 0, total: 0 }

      for (const source of sources) {
        const sourceLabel = SOURCE_LABELS[source] || source
        const targetFiles = browserStore.files
        if (!targetFiles.length) break

        wizardStepStatus.value = `${sourceLabel} ${t('wizard.statusRunning')}`
        wizardStepProgress.value = { type: 'lrc', source: sourceLabel, current: 0, total: targetFiles.length, ok: 0, notFound: 0, noSync: 0, errors: 0, currentFile: '' }

        // 실시간 진행 감시
        const stopProgressWatch = watch(() => jobStore.lrcJob, (job) => {
          if (!job || job.folderPath !== folderPath) return
          wizardStepProgress.value = {
            type: 'lrc', source: sourceLabel,
            current: job.current, total: job.total,
            ok: job.ok, notFound: job.notFound, noSync: job.noSync, errors: job.errors,
            currentFile: job.currentFile,
          }
          if (job.total > 0) {
            wizardStepStatus.value = `${sourceLabel} ${job.current}/${job.total}`
          }
        }, { deep: true })

        await new Promise(resolve => {
          _wizardCurrentResolve = resolve
          jobStore.startLrcJob({ files: targetFiles, source, apiMode: 'browser', routePath: '/wizard', routeLabel: folderName, folderPath, sourceLabel })
          const unwatch = watch(() => jobStore.lrcJob?.done, (done) => {
            if (done && jobStore.lrcJob?.folderPath === folderPath) {
              unwatch()
              stopProgressWatch()
              // 누적 결과 합산
              const job = jobStore.lrcJob
              if (job) {
                cumulativeResult.ok += job.ok
                cumulativeResult.notFound += job.notFound
                cumulativeResult.noSync += job.noSync
                cumulativeResult.errors += job.errors
                cumulativeResult.total += job.total
              }
              _wizardCurrentResolve = null
              resolve()
            }
          })
        })
      }
      wizardStepProgress.value = null
      wizardStepsResults.value[i] = cumulativeResult

    } else if (step.id === 'youtube') {
      // 자동: YouTube 백그라운드 작업 시작 → 완료 대기
      const allFiles = browserStore.files.filter(f => f.scanned !== false)
      if (allFiles.length) {
        wizardStepStatus.value = t('wizard.statusRunning')
        wizardStepProgress.value = { type: 'youtube', current: 0, total: allFiles.length, found: 0, currentFile: '' }
        const folderPath = browserStore.selectedFolder?.path || ''
        const folderName = browserStore.selectedFolder?.name || ''

        // 실시간 진행 감시
        const stopProgressWatch = watch(() => jobStore.youtubeJob, (job) => {
          if (!job || job.folderPath !== folderPath) return
          wizardStepProgress.value = {
            type: 'youtube',
            current: job.current, total: job.total,
            found: job.found, currentFile: job.currentFile,
          }
          if (job.total > 0) {
            wizardStepStatus.value = `YouTube MV ${job.current}/${job.total}`
          }
        }, { deep: true })

        await new Promise(resolve => {
          _wizardCurrentResolve = resolve
          jobStore.startYoutubeJob({ files: allFiles, routePath: '/wizard', routeLabel: folderName, folderPath })
          const unwatch = watch(() => jobStore.youtubeJob?.done, (done) => {
            if (done && jobStore.youtubeJob?.folderPath === folderPath) {
              unwatch()
              stopProgressWatch()
              const job = jobStore.youtubeJob
              if (job) {
                wizardStepsResults.value[i] = { type: 'youtube', found: job.found, total: job.current }
              }
              _wizardCurrentResolve = null
              resolve()
            }
          })
        })
        wizardStepProgress.value = null
      }

    } else if (step.id === 'rename') {
      if (step.renamePattern) {
        // 자동: 선택한 프리셋으로 바로 API 호출
        const files = browserStore.files
        if (files.length) {
          wizardStepStatus.value = `${files.length}개 ${t('wizard.statusRunning')}`
          try {
            const paths = files.map(f => f.path)
            await browseApi.renameByTags(paths, step.renamePattern)
            wizardStepsResults.value[i] = { type: 'rename', total: files.length }
            const folderPath = browserStore.selectedFolder?.path
            if (folderPath) {
              await browserStore.reloadCurrent(folderPath)
            }
          } catch { /* ignore */ }
        }
      } else {
        // 인터랙티브: RenameByTagsModal 열기 → 닫힐 때까지 대기
        wizardStepStatus.value = t('wizard.statusRunning')
        showRenameModal.value = true
        wizardWaitingNext.value = true
        await new Promise(resolve => { _wizardRenameResolve = resolve; _wizardCurrentResolve = resolve })
        _wizardCurrentResolve = null
      }

    } else if (step.id === 'albumCard') {
      // 자동: HTML 내보내기
      const path = browserStore.selectedFolder?.path
      if (path) {
        wizardStepStatus.value = t('wizard.statusRunning')
        exportingHtml.value = true
        try {
          await browseApi.exportFolderHtml(path, locale.value)
          browserStore.reloadCurrent(path)
        } catch { /* ignore */ } finally {
          exportingHtml.value = false
        }
      }
    }

    if (wizardAborted.value) break

    wizardStepsDone.value[i] = true
    wizardStepsDone.value = [...wizardStepsDone.value]
    wizardStepsResults.value = [...wizardStepsResults.value]
  }

  if (!wizardAborted.value) {
    wizardCurrentStep.value = -1
    wizardStepProgress.value = null
    wizardIsFinished.value = true
    wizardWaitingNext.value = false
  }
}

// 완료 후 파일 목록 갱신: 그룹 모드이면 loadRecursiveFiles, 아니면 loadFiles
async function _reloadAfterJob(folderPath) {
  await browserStore.reloadCurrent(folderPath)
}

// LRC 완료 감지: 파일 목록 갱신 + 토스트
watch(() => jobStore.lrcJob?.done, async (done) => {
  if (!done) return
  const job = jobStore.lrcJob
  if (!job || job.routePath !== '/browser' || job.folderPath !== _currentFolderPath.value) return
  const parts = []
  if (job.ok) parts.push(t('browser.lrcSaved', { n: job.ok }))
  if (job.noSync) parts.push(t('browser.lrcNoSync', { n: job.noSync }))
  if (job.notFound) parts.push(t('browser.lrcNotFound', { n: job.notFound }))
  if (job.errors) parts.push(t('browser.lrcErrors', { n: job.errors }))
  toastStore.success(parts.join(' · ') || t('browser.lrcDone'))
  if (job.ok > 0) {
    await _reloadAfterJob(job.folderPath)
  }
})

// YouTube 완료 감지: 파일 목록 갱신 + 토스트
watch(() => jobStore.youtubeJob?.done, async (done) => {
  if (!done) return
  const job = jobStore.youtubeJob
  if (!job || job.routePath !== '/browser' || job.folderPath !== _currentFolderPath.value) return
  if (job.notConfigured) {
    toastStore.info(t('browser.ytNotConfigured'))
  } else {
    toastStore.success(t('browser.ytDone', { n: job.found }))
    if (job.found > 0) {
      await _reloadAfterJob(job.folderPath)
    }
  }
})

// LRC 파일별 실시간 has_lrc 반영 (같은 폴더에 있을 때)
watch(() => jobStore.lrcJob?.lastOkPath, (path) => {
  if (path && jobStore.lrcJob?.folderPath === _currentFolderPath.value) {
    browserStore.updateFile({ path, has_lrc: true })
  }
})

// YouTube URL 실시간 반영 (같은 폴더에 있을 때)
watch(() => jobStore.youtubeJob?.lastFoundResult, (result) => {
  if (result && jobStore.youtubeJob?.folderPath === _currentFolderPath.value) {
    browserStore.updateFiles([result.path], { youtube_url: result.url })
  }
})
</script>

<style scoped>
.btn-toolbar {
  @apply px-2.5 py-1.5 text-xs text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-white
         bg-gray-100 dark:bg-gray-800 hover:bg-gray-200 dark:hover:bg-gray-700
         rounded-lg transition-colors whitespace-nowrap;
}
.btn-toolbar-active {
  @apply !bg-blue-100 !text-blue-700 dark:!bg-blue-900/30 dark:!text-blue-400;
}

/* LRC 로딩바 */
@keyframes lrc-progress {
  0%   { transform: translateX(-100%); }
  50%  { transform: translateX(0%); }
  100% { transform: translateX(100%); }
}
.animate-lrc-progress {
  width: 40%;
  animation: lrc-progress 1.4s ease-in-out infinite;
}

/* 토스트 트랜지션 */
.toast-enter-active, .toast-leave-active { transition: opacity 0.3s, transform 0.3s; }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateX(-50%) translateY(8px); }
</style>
