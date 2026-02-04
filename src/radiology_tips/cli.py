"""CLI 인터페이스"""

import os
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.tree import Tree

from .classifiers import AIClassifier, KeywordClassifier
from .data import Database
from .models import DISEASE_ENTITIES, Subspecialty, Tip
from .notion import NotionSync

app = typer.Typer(
    name="radtip",
    help="영상의학과 판독 팁 정리 및 Notion 연동 프로그램",
    add_completion=False,
)
console = Console()


def get_db() -> Database:
    """데이터베이스 인스턴스 반환"""
    return Database()


def get_classifier(use_ai: bool = False):
    """분류기 인스턴스 반환"""
    if use_ai:
        ai_classifier = AIClassifier()
        if ai_classifier.is_available():
            return ai_classifier
        console.print("[yellow]AI API 키가 설정되지 않아 키워드 분류를 사용합니다.[/yellow]")
    return KeywordClassifier()


def get_notion() -> Optional[NotionSync]:
    """Notion 클라이언트 반환"""
    notion = NotionSync()
    if notion.is_available():
        return notion
    return None


@app.command()
def add(
    tip_content: Optional[str] = typer.Argument(None, help="팁 내용 (비워두면 대화형 입력)"),
    use_ai: bool = typer.Option(False, "--ai", "-a", help="AI 분류 사용"),
    subspecialty: Optional[str] = typer.Option(None, "--subspecialty", "-s", help="세부 전공 직접 지정"),
    disease: Optional[str] = typer.Option(None, "--disease", "-d", help="질환 직접 지정"),
    modality: Optional[str] = typer.Option(None, "--modality", "-m", help="영상 기법 (CT, MRI, US, XR 등)"),
    source: Optional[str] = typer.Option(None, "--source", help="출처"),
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="태그 (쉼표로 구분)"),
    sync_notion: bool = typer.Option(False, "--sync", help="Notion에 바로 동기화"),
):
    """새 판독 팁 추가"""
    db = get_db()
    classifier = get_classifier(use_ai)

    # 팁 내용 입력
    if tip_content is None:
        console.print("\n[bold cyan]📝 새 판독 팁 입력[/bold cyan]")
        console.print("[dim]여러 줄 입력 시 빈 줄을 두 번 입력하면 종료됩니다.[/dim]\n")

        lines = []
        empty_count = 0
        while True:
            line = Prompt.ask("", default="")
            if line == "":
                empty_count += 1
                if empty_count >= 2:
                    break
                lines.append("")
            else:
                empty_count = 0
                lines.append(line)

        tip_content = "\n".join(lines).strip()

    if not tip_content:
        console.print("[red]팁 내용이 비어있습니다.[/red]")
        raise typer.Exit(1)

    # 분류 수행
    if subspecialty and disease:
        # 직접 지정된 경우
        try:
            subspec = Subspecialty(subspecialty)
        except ValueError:
            console.print(f"[red]잘못된 subspecialty: {subspecialty}[/red]")
            raise typer.Exit(1)

        result_subspecialty = subspec
        result_disease = disease
        confidence = 1.0
        suggested_tags = []
        suggested_modality = modality
    else:
        # 자동 분류
        console.print("\n[cyan]🔍 팁 분류 중...[/cyan]")
        result = classifier.classify(tip_content)
        result_subspecialty = result.subspecialty
        result_disease = result.disease_entity
        confidence = result.confidence
        suggested_tags = result.suggested_tags
        suggested_modality = result.suggested_modality or modality

        # 분류 결과 표시
        korean_name = Subspecialty.get_korean_name(result_subspecialty.value)
        console.print(f"\n[green]✓ 분류 결과:[/green]")
        console.print(f"  • Subspecialty: [bold]{korean_name}[/bold] ({result_subspecialty.value})")
        console.print(f"  • Disease: [bold]{result_disease}[/bold]")
        console.print(f"  • 신뢰도: [bold]{confidence:.0%}[/bold]")

        if suggested_modality:
            console.print(f"  • Modality: [bold]{suggested_modality}[/bold]")

        if suggested_tags:
            console.print(f"  • 추천 태그: [bold]{', '.join(suggested_tags)}[/bold]")

        # 분류 확인
        if confidence < 0.7:
            console.print("\n[yellow]⚠ 신뢰도가 낮습니다. 분류를 수정하시겠습니까?[/yellow]")
            if Confirm.ask("분류 수정", default=False):
                result_subspecialty, result_disease = _manual_classification()

    # 태그 처리
    final_tags = suggested_tags if not tags else [t.strip() for t in tags.split(",")]

    # 팁 생성
    tip = Tip(
        content=tip_content,
        subspecialty=result_subspecialty,
        disease_entity=result_disease,
        tags=final_tags,
        modality=suggested_modality or modality,
        source=source,
        confidence=confidence,
    )

    # 저장
    tip_id = db.add_tip(tip)
    tip.id = tip_id

    console.print(f"\n[green]✓ 팁이 저장되었습니다. (ID: {tip_id})[/green]")

    # Notion 동기화
    if sync_notion:
        notion = get_notion()
        if notion:
            try:
                console.print("[cyan]📤 Notion에 동기화 중...[/cyan]")
                page_id = notion.sync_tip(tip)
                tip.notion_page_id = page_id
                db.update_tip(tip)
                console.print(f"[green]✓ Notion 동기화 완료[/green]")
            except Exception as e:
                console.print(f"[red]Notion 동기화 실패: {e}[/red]")
        else:
            console.print("[yellow]Notion API가 설정되지 않았습니다.[/yellow]")


def _manual_classification() -> tuple[Subspecialty, str]:
    """수동 분류 입력"""
    # Subspecialty 선택
    console.print("\n[cyan]Subspecialty 선택:[/cyan]")
    subspecialties = [s for s in Subspecialty if s != Subspecialty.UNKNOWN]

    for i, s in enumerate(subspecialties, 1):
        korean = Subspecialty.get_korean_name(s.value)
        console.print(f"  {i}. {korean} ({s.value})")

    choice = Prompt.ask("번호 선택", default="1")
    try:
        subspec = subspecialties[int(choice) - 1]
    except (ValueError, IndexError):
        subspec = Subspecialty.UNKNOWN

    # Disease entity 선택/입력
    diseases = DISEASE_ENTITIES.get(subspec.value, [])
    if diseases:
        console.print(f"\n[cyan]Disease Entity 선택 (또는 직접 입력):[/cyan]")
        for i, d in enumerate(diseases[:20], 1):
            console.print(f"  {i}. {d}")

        if len(diseases) > 20:
            console.print(f"  ... 외 {len(diseases) - 20}개")

        disease_input = Prompt.ask("번호 또는 이름 입력", default="1")
        try:
            disease = diseases[int(disease_input) - 1]
        except (ValueError, IndexError):
            disease = disease_input
    else:
        disease = Prompt.ask("Disease entity 입력")

    return subspec, disease


@app.command()
def list(
    subspecialty: Optional[str] = typer.Option(None, "--subspecialty", "-s", help="세부 전공 필터"),
    disease: Optional[str] = typer.Option(None, "--disease", "-d", help="질환 필터"),
    limit: int = typer.Option(20, "--limit", "-n", help="표시할 최대 개수"),
):
    """저장된 팁 목록 조회"""
    db = get_db()

    if subspecialty:
        try:
            subspec = Subspecialty(subspecialty)
            if disease:
                tips = db.get_tips_by_disease(subspec, disease)
            else:
                tips = db.get_tips_by_subspecialty(subspec)
        except ValueError:
            console.print(f"[red]잘못된 subspecialty: {subspecialty}[/red]")
            raise typer.Exit(1)
    else:
        tips = db.get_all_tips()

    if not tips:
        console.print("[yellow]저장된 팁이 없습니다.[/yellow]")
        return

    # 테이블 생성
    table = Table(title=f"📚 판독 팁 목록 (총 {len(tips)}개)")
    table.add_column("ID", style="dim", width=5)
    table.add_column("Subspecialty", width=12)
    table.add_column("Disease", width=20)
    table.add_column("내용", width=50)
    table.add_column("Modality", width=8)
    table.add_column("동기화", width=6)

    for tip in tips[:limit]:
        subspec = tip.subspecialty
        if isinstance(subspec, Subspecialty):
            korean = Subspecialty.get_korean_name(subspec.value)
        else:
            korean = Subspecialty.get_korean_name(subspec)

        content = tip.content[:47] + "..." if len(tip.content) > 50 else tip.content
        content = content.replace("\n", " ")

        synced = "✓" if tip.notion_page_id else ""

        table.add_row(
            str(tip.id),
            korean,
            tip.disease_entity,
            content,
            tip.modality or "",
            synced,
        )

    console.print(table)

    if len(tips) > limit:
        console.print(f"\n[dim]... 외 {len(tips) - limit}개의 팁이 더 있습니다.[/dim]")


@app.command()
def show(tip_id: int = typer.Argument(..., help="팁 ID")):
    """특정 팁 상세 조회"""
    db = get_db()
    tip = db.get_tip(tip_id)

    if not tip:
        console.print(f"[red]팁을 찾을 수 없습니다: {tip_id}[/red]")
        raise typer.Exit(1)

    subspec = tip.subspecialty
    if isinstance(subspec, Subspecialty):
        korean = Subspecialty.get_korean_name(subspec.value)
        subspec_value = subspec.value
    else:
        korean = Subspecialty.get_korean_name(subspec)
        subspec_value = subspec

    panel_content = f"""[bold]Subspecialty:[/bold] {korean} ({subspec_value})
[bold]Disease:[/bold] {tip.disease_entity}
[bold]Modality:[/bold] {tip.modality or '-'}
[bold]Tags:[/bold] {', '.join(tip.tags) if tip.tags else '-'}
[bold]Source:[/bold] {tip.source or '-'}
[bold]신뢰도:[/bold] {tip.confidence:.0%}
[bold]생성:[/bold] {tip.created_at.strftime('%Y-%m-%d %H:%M')}
[bold]Notion:[/bold] {'동기화됨' if tip.notion_page_id else '미동기화'}

[bold cyan]내용:[/bold cyan]
{tip.content}"""

    console.print(Panel(panel_content, title=f"📝 팁 #{tip_id}"))


@app.command()
def search(query: str = typer.Argument(..., help="검색어")):
    """팁 검색"""
    db = get_db()
    tips = db.search_tips(query)

    if not tips:
        console.print(f"[yellow]'{query}'에 대한 검색 결과가 없습니다.[/yellow]")
        return

    console.print(f"\n[green]'{query}' 검색 결과: {len(tips)}개[/green]\n")

    for tip in tips:
        subspec = tip.subspecialty
        if isinstance(subspec, Subspecialty):
            korean = Subspecialty.get_korean_name(subspec.value)
        else:
            korean = Subspecialty.get_korean_name(subspec)

        content = tip.content[:100] + "..." if len(tip.content) > 100 else tip.content
        content = content.replace("\n", " ")

        console.print(f"[bold]#{tip.id}[/bold] [{korean}] {tip.disease_entity}")
        console.print(f"  {content}")
        console.print()


@app.command()
def delete(
    tip_id: int = typer.Argument(..., help="삭제할 팁 ID"),
    force: bool = typer.Option(False, "--force", "-f", help="확인 없이 삭제"),
):
    """팁 삭제"""
    db = get_db()
    tip = db.get_tip(tip_id)

    if not tip:
        console.print(f"[red]팁을 찾을 수 없습니다: {tip_id}[/red]")
        raise typer.Exit(1)

    if not force:
        content = tip.content[:50] + "..." if len(tip.content) > 50 else tip.content
        console.print(f"[yellow]삭제할 팁: {content}[/yellow]")
        if not Confirm.ask("정말 삭제하시겠습니까?", default=False):
            console.print("[dim]취소되었습니다.[/dim]")
            return

    db.delete_tip(tip_id)
    console.print(f"[green]✓ 팁이 삭제되었습니다. (ID: {tip_id})[/green]")


@app.command()
def stats():
    """통계 조회"""
    db = get_db()
    stats = db.get_statistics()

    console.print("\n[bold cyan]📊 판독 팁 통계[/bold cyan]\n")
    console.print(f"총 팁 수: [bold]{stats['total']}[/bold]개\n")

    if stats["by_subspecialty"]:
        tree = Tree("📁 Subspecialty별 분류")

        for subspec, count in sorted(
            stats["by_subspecialty"].items(),
            key=lambda x: x[1],
            reverse=True,
        ):
            korean = Subspecialty.get_korean_name(subspec)
            branch = tree.add(f"[bold]{korean}[/bold] ({count}개)")

            # 해당 subspecialty의 disease별 통계
            disease_stats = {
                k.split("/")[1]: v
                for k, v in stats["by_disease"].items()
                if k.startswith(f"{subspec}/")
            }

            for disease, d_count in sorted(
                disease_stats.items(),
                key=lambda x: x[1],
                reverse=True,
            )[:5]:
                branch.add(f"{disease}: {d_count}개")

            if len(disease_stats) > 5:
                branch.add(f"[dim]... 외 {len(disease_stats) - 5}개[/dim]")

        console.print(tree)


@app.command()
def sync(
    all_tips: bool = typer.Option(False, "--all", "-a", help="모든 팁 동기화"),
    tip_id: Optional[int] = typer.Option(None, "--id", "-i", help="특정 팁만 동기화"),
):
    """Notion에 팁 동기화"""
    db = get_db()
    notion = get_notion()

    if not notion:
        console.print("[red]Notion API가 설정되지 않았습니다.[/red]")
        console.print("\n다음 환경변수를 설정해주세요:")
        console.print("  • NOTION_TOKEN: Notion Integration Token")
        console.print("  • NOTION_PARENT_PAGE_ID: 팁을 저장할 상위 페이지 ID")
        raise typer.Exit(1)

    # 구조 설정
    console.print("[cyan]📁 Notion 구조 설정 중...[/cyan]")
    try:
        notion.setup_structure()
        console.print("[green]✓ Notion 구조 설정 완료[/green]")
    except Exception as e:
        console.print(f"[red]Notion 구조 설정 실패: {e}[/red]")
        raise typer.Exit(1)

    # 동기화할 팁 선택
    if tip_id:
        tip = db.get_tip(tip_id)
        if not tip:
            console.print(f"[red]팁을 찾을 수 없습니다: {tip_id}[/red]")
            raise typer.Exit(1)
        tips = [tip]
    elif all_tips:
        tips = db.get_all_tips()
    else:
        tips = db.get_unsynced_tips()

    if not tips:
        console.print("[yellow]동기화할 팁이 없습니다.[/yellow]")
        return

    console.print(f"\n[cyan]📤 {len(tips)}개 팁 동기화 중...[/cyan]")

    success_count = 0
    for tip in tips:
        try:
            page_id = notion.sync_tip(tip)
            tip.notion_page_id = page_id
            db.update_tip(tip)
            success_count += 1
            console.print(f"  ✓ #{tip.id} 동기화 완료")
        except Exception as e:
            console.print(f"  [red]✗ #{tip.id} 실패: {e}[/red]")

    console.print(f"\n[green]✓ 동기화 완료: {success_count}/{len(tips)}개[/green]")


@app.command()
def subspecialties():
    """사용 가능한 subspecialty 목록"""
    console.print("\n[bold cyan]📋 Subspecialty 목록[/bold cyan]\n")

    table = Table()
    table.add_column("코드", style="cyan")
    table.add_column("한글명")
    table.add_column("Disease Entity 수", justify="right")

    for subspec in Subspecialty:
        if subspec == Subspecialty.UNKNOWN:
            continue

        korean = Subspecialty.get_korean_name(subspec.value)
        disease_count = len(DISEASE_ENTITIES.get(subspec.value, []))
        table.add_row(subspec.value, korean, str(disease_count))

    console.print(table)


@app.command()
def diseases(
    subspecialty: str = typer.Argument(..., help="Subspecialty 코드"),
):
    """특정 subspecialty의 disease entity 목록"""
    try:
        subspec = Subspecialty(subspecialty)
    except ValueError:
        console.print(f"[red]잘못된 subspecialty: {subspecialty}[/red]")
        console.print("사용 가능한 subspecialty: " + ", ".join(s.value for s in Subspecialty if s != Subspecialty.UNKNOWN))
        raise typer.Exit(1)

    diseases = DISEASE_ENTITIES.get(subspec.value, [])
    korean = Subspecialty.get_korean_name(subspec.value)

    console.print(f"\n[bold cyan]📋 {korean} ({subspec.value}) Disease Entity 목록[/bold cyan]\n")

    for i, disease in enumerate(diseases, 1):
        console.print(f"  {i:2}. {disease}")


@app.command()
def interactive():
    """대화형 모드로 팁 입력"""
    console.print(Panel.fit(
        "[bold cyan]🏥 영상의학과 판독 팁 정리 프로그램[/bold cyan]\n\n"
        "판독하면서 배운 팁들을 입력하면\n"
        "자동으로 분류하여 정리해드립니다!\n\n"
        "[dim]종료하려면 'q' 또는 'quit'을 입력하세요.[/dim]",
    ))

    db = get_db()
    classifier = get_classifier(use_ai=True)

    while True:
        console.print("\n" + "=" * 50)
        tip_content = Prompt.ask("\n[bold]💡 새 팁 입력[/bold]")

        if tip_content.lower() in ("q", "quit", "exit"):
            console.print("\n[dim]프로그램을 종료합니다.[/dim]")
            break

        if not tip_content.strip():
            continue

        # 분류
        result = classifier.classify(tip_content)
        korean = Subspecialty.get_korean_name(result.subspecialty.value)

        console.print(f"\n[green]✓ 분류:[/green] {korean} > {result.disease_entity}")
        console.print(f"[dim]  신뢰도: {result.confidence:.0%}[/dim]")

        if result.suggested_modality:
            console.print(f"[dim]  Modality: {result.suggested_modality}[/dim]")

        # 저장 확인
        if Confirm.ask("저장하시겠습니까?", default=True):
            tip = Tip(
                content=tip_content,
                subspecialty=result.subspecialty,
                disease_entity=result.disease_entity,
                tags=result.suggested_tags,
                modality=result.suggested_modality,
                confidence=result.confidence,
            )

            tip_id = db.add_tip(tip)
            console.print(f"[green]✓ 저장 완료! (ID: {tip_id})[/green]")
        else:
            console.print("[dim]취소되었습니다.[/dim]")


@app.command()
def export(
    output: str = typer.Argument("tips_export.json", help="출력 파일 경로"),
    subspecialty: Optional[str] = typer.Option(None, "--subspecialty", "-s", help="특정 subspecialty만 내보내기"),
):
    """팁을 JSON 파일로 내보내기"""
    import json

    db = get_db()

    if subspecialty:
        try:
            subspec = Subspecialty(subspecialty)
            tips = db.get_tips_by_subspecialty(subspec)
        except ValueError:
            console.print(f"[red]잘못된 subspecialty: {subspecialty}[/red]")
            raise typer.Exit(1)
    else:
        tips = db.get_all_tips()

    if not tips:
        console.print("[yellow]내보낼 팁이 없습니다.[/yellow]")
        return

    # JSON으로 변환
    data = []
    for tip in tips:
        tip_dict = tip.model_dump()
        # datetime을 문자열로 변환
        tip_dict["created_at"] = tip.created_at.isoformat()
        tip_dict["updated_at"] = tip.updated_at.isoformat()
        data.append(tip_dict)

    with open(output, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    console.print(f"[green]✓ {len(tips)}개 팁을 {output}로 내보냈습니다.[/green]")


@app.command(name="import")
def import_tips(
    input_file: str = typer.Argument(..., help="가져올 JSON 파일 경로"),
    skip_duplicates: bool = typer.Option(True, "--skip-duplicates", help="중복 팁 건너뛰기"),
):
    """JSON 파일에서 팁 가져오기"""
    import json

    if not Path(input_file).exists():
        console.print(f"[red]파일을 찾을 수 없습니다: {input_file}[/red]")
        raise typer.Exit(1)

    db = get_db()

    with open(input_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        console.print("[red]잘못된 형식입니다. JSON 배열이어야 합니다.[/red]")
        raise typer.Exit(1)

    existing_contents = {tip.content for tip in db.get_all_tips()} if skip_duplicates else set()

    imported = 0
    skipped = 0

    for item in data:
        content = item.get("content", "")

        if skip_duplicates and content in existing_contents:
            skipped += 1
            continue

        try:
            tip = Tip(
                content=content,
                subspecialty=Subspecialty(item.get("subspecialty", "unknown")),
                disease_entity=item.get("disease_entity", "unknown"),
                tags=item.get("tags", []),
                modality=item.get("modality"),
                source=item.get("source"),
                confidence=item.get("confidence", 1.0),
            )
            db.add_tip(tip)
            imported += 1
        except Exception as e:
            console.print(f"[yellow]가져오기 실패: {e}[/yellow]")

    console.print(f"[green]✓ {imported}개 팁을 가져왔습니다.[/green]")
    if skipped:
        console.print(f"[dim]{skipped}개 중복 팁을 건너뛰었습니다.[/dim]")


if __name__ == "__main__":
    app()
