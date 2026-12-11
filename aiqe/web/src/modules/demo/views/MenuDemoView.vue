<script setup>
import { computed } from 'vue'
import PageHeader from '@/components/PageHeader.vue'
import { menuTree, moduleList } from '@/core/modules'

defineOptions({ name: 'DemoMenu' })

/** 把多级菜单拍平，便于按层级展示 */
function flatten(nodes, depth = 0) {
  return nodes.flatMap((node) => [
    {
      key: node.key,
      title: node.title,
      route: node.route ?? '',
      depth,
      isLeaf: !node.children?.length
    },
    ...flatten(node.children ?? [], depth + 1)
  ])
}

const menuRows = computed(() => flatten(menuTree))
</script>

<template>
  <div class="page">
    <PageHeader
      eyebrow="MODULE DEMO"
      title="菜单与模块示例"
      subtitle="左侧菜单与路由均由各业务模块自注册，新增模块无需改动框架"
    />

    <div class="split">
      <section class="block">
        <div class="block__head">
          <h2>当前菜单结构</h2>
          <span class="mono muted">{{ menuRows.length }} NODES</span>
        </div>

        <div class="tree">
          <div
            v-for="row in menuRows"
            :key="row.key"
            class="tree__row"
            :class="{ 'is-leaf': row.isLeaf }"
            :style="{ '--depth': row.depth }"
          >
            <span>{{ row.title }}</span>
            <code>{{ row.route || 'GROUP' }}</code>
          </div>
        </div>
      </section>

      <section class="block">
        <div class="block__head">
          <h2>模块注册表</h2>
          <span class="mono muted">AUTO LOADED</span>
        </div>

        <el-table :data="moduleList" size="default">
          <el-table-column prop="title" label="模块" min-width="120" />
          <el-table-column prop="name" label="标识" width="90">
            <template #default="{ row }">
              <span class="mono muted">{{ row.name }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="routeCount" label="路由" width="70" align="center" />
          <el-table-column prop="menuCount" label="菜单" width="70" align="center" />
        </el-table>
      </section>
    </div>

    <div class="note" style="margin-top: 22px">
      <el-icon><InfoFilled /></el-icon>
      <span>
        新增业务模块时，只需在 <b>src/modules/</b> 下创建目录并导出
        <b>index.js</b>（routes / menus / quickLinks），
        <b>src/core/modules.js</b> 会自动收集，无需修改路由、菜单或已有模块代码。
      </span>
    </div>
  </div>
</template>
