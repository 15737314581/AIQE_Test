<script setup>
/**
 * convert 视图的章节编辑器：按解析结果渲染表格 / 列表 / 代码 / 文本
 * 直接修改父级传入的 section 结构，保存时由 stringifyDocument 还原 Markdown
 */
const props = defineProps({
  section: { type: Object, required: true },
  disabled: { type: Boolean, default: false }
})

function addRow() {
  const columns = props.section.headers?.length || 1
  props.section.rows.push(new Array(columns).fill(''))
}

function removeRow(index) {
  props.section.rows.splice(index, 1)
}

function addItem() {
  props.section.items.push('')
  if (Array.isArray(props.section.itemLevels)) props.section.itemLevels.push(0)
}

function removeItem(index) {
  props.section.items.splice(index, 1)
  if (Array.isArray(props.section.itemLevels)) props.section.itemLevels.splice(index, 1)
}
</script>

<template>
  <div class="fm-section-editor">
    <template v-if="section.kind === 'table'">
      <table class="fm-table fm-table--edit">
        <thead>
          <tr>
            <th v-for="(header, index) in section.headers" :key="index">{{ header }}</th>
            <th v-if="!disabled" class="fm-table__op">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, rowIndex) in section.rows" :key="rowIndex">
            <td v-for="(_, cellIndex) in section.headers" :key="cellIndex">
              <el-input
                v-model="row[cellIndex]"
                size="small"
                :disabled="disabled"
                :placeholder="`${section.headers[cellIndex]}`"
              />
            </td>
            <td v-if="!disabled" class="fm-table__op">
              <el-button link type="danger" size="small" @click="removeRow(rowIndex)">
                删除
              </el-button>
            </td>
          </tr>
        </tbody>
      </table>
      <el-button v-if="!disabled" size="small" text @click="addRow">+ 新增一行</el-button>
    </template>

    <template v-else-if="section.kind === 'list'">
      <div class="fm-list-editor">
        <div v-for="(item, index) in section.items" :key="index" class="fm-list-editor__row">
          <span class="fm-list-editor__index">{{ section.ordered ? `${index + 1}.` : '-' }}</span>
          <el-input v-model="section.items[index]" size="small" :disabled="disabled" />
          <el-button
            v-if="!disabled"
            link
            type="danger"
            size="small"
            @click="removeItem(index)"
          >
            删除
          </el-button>
        </div>
      </div>
      <el-button v-if="!disabled" size="small" text @click="addItem">+ 新增一条</el-button>
    </template>

    <template v-else-if="section.kind === 'code'">
      <el-input
        v-model="section.code"
        type="textarea"
        :rows="6"
        :disabled="disabled"
        class="fm-editor-input"
        spellcheck="false"
      />
    </template>

    <template v-else-if="section.kind === 'text'">
      <el-input
        v-model="section.raw"
        type="textarea"
        :rows="3"
        :disabled="disabled"
        spellcheck="false"
      />
    </template>

    <p v-else class="fm-hint">该章节暂无内容</p>
  </div>
</template>
