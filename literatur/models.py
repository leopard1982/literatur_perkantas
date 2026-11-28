from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.contrib.auth.models import  User
from django.db.models import Sum,Count,F
import uuid
import hashlib
import logging
from pdf2image import convert_from_bytes
from django.conf import settings
import os
import datetime
from django.contrib import messages
import re
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger(__name__)


EMAIL_FOOTER_INFO = (
	"E-book Litanas dapat dibaca di platform web: https://literatur.leopardos.tech\n"
	"atau dengan melalui aplikasi mobile yang akan dikirimkan oleh admin kami (selama dalam masa percobaan ini), "
	"apabila sudah grand launching kaka bisa upgrade melalui google play store dan login menggunakan akun yang kaka buat saat ini."
)


def tambah_footer_email(message):
	"""Sisipkan info E-book sebelum penutup 'Salam,' pada isi email."""
	penutup = "\n\n\nSalam,"
	if penutup in message:
		return message.replace(penutup, "\n\n" + EMAIL_FOOTER_INFO + penutup, 1)
	return message + "\n\n" + EMAIL_FOOTER_INFO


def format_email_body(isi, sapaan="Ka"):
	# format sama dengan email registrasi di halaman landing (literatur/views.py)
	return tambah_footer_email(f"\nHallo {sapaan}, {isi}\n\n\nTerima kasih dan Tuhan memberkati! \n\n\nSalam, \n\n\nLiteratur Perkantas Nasional \n\n\nTautan Literatur Nasional Perkantas: {settings.SITE_URL}")


def kirim_email_pembelian(payment, disetujui=False):
	"""Kirim email rincian pembelian buku: status menunggu konfirmasi atau disetujui bendahara."""
	user = payment.user
	if not user or not user.email:
		return False
	nama = (user.get_full_name() or user.username).strip()
	rincian = {}
	for d in MyPaymentDetail.objects.filter(payment=payment).select_related('book').order_by('id'):
		judul = d.book.judul if d.book else "(buku dihapus)"
		item = rincian.setdefault((judul, d.harga), 0)
		rincian[(judul, d.harga)] = item + 1
	baris = []
	total = 0
	for no, ((judul, harga), qty) in enumerate(rincian.items(), start=1):
		subtotal = harga * qty
		total += subtotal
		baris.append(f"{no}. {judul}\n   Rp {int(harga):,} x {qty} = Rp {int(subtotal):,}".replace(",", "."))
	dibuat = payment.created_at
	if timezone.is_aware(dibuat):
		dibuat = timezone.localtime(dibuat)
	waktu = dibuat.strftime("%d-%m-%Y %H:%M")
	catatan = (
		"Selamat, pembelian buku kaka sudah disetujui."
		if disetujui else
		"Pembelian sedang menunggu konfirmasi, setelah disetujui akan diberikan notifikasi via email."
	)
	isi = (
		f"Dear Kaka {nama},\n\n"
		f"Pembelian atas buku dengan detail:\n\n" + "\n".join(baris) +
		f"\n\nTotal: Rp {int(total):,}".replace(",", ".") +
		f"\nNomor invoice: {payment.payment}"
		f"\nTanggal & jam pembelian: {waktu}\n\n"
		f"Catatan: {catatan}\n\n"
		f"{EMAIL_FOOTER_INFO}\n\n"
		"Terima kasih dan Tuhan memberkati!\n\nSalam,\nLiteratur Perkantas Nasional"
	)
	try:
		send_mail(
			"Pembelian Buku Disetujui" if disetujui else "Pembelian Buku Menunggu Konfirmasi",
			isi, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False,
		)
		return True
	except Exception:
		logger.exception("Gagal mengirim email pembelian %s ke %s", payment.payment, user.email)
		return False


colornya = [
	('pink','pink'),
	('blue','blue'),
	('red','red'),
	('yellow','yellow'),
	('green','green'),
	('chocolate','chocolate'),
	('cyan','cyan'),
	('magenta','magenta'),
	('purple','purple'),
	('violet','violet'),
	('grey','grey')
]

payment = [
	('BCA','BCA'),
	('Mandiri','Mandiri')
]

leveling = [
	('silver','silver'),
	('gold','gold'),
	('platinum','platinum')
]

tipe = [
	('free','free'),
	('subscribe','subscribe'),
	('buy','buy')
]

#buku a b c --> silver --> 20rb --> semi google point ditandai
#tanda 1 buku dibaca --> totalan 10.000.000 --> buku sering dibaca --> % keuntungan 
#buku d e f --> gold --> 50rb 
#buku g h i --> platinum --> 100rb
##counting klik buku reset setiap awal bulan
#preview...
#buku lifetime --> buku i

class Category(models.Model):
	nama = models.CharField(max_length=30,default="")
	keterangan = models.CharField(max_length=100,default="")
	gambar = models.ImageField(upload_to='gambar_category',blank=True,null=True)

	def __str__(self):
		return f"{self.nama}"

class UserDetail(models.Model):
	user= models.OneToOneField(User,on_delete=models.DO_NOTHING)
	id_customer = models.UUIDField(auto_created=True,editable=False,default=uuid.uuid4)
	id_perkantas = models.CharField(max_length=100,null=True,blank=True,verbose_name="ID Data Perkantas")
	alias = models.CharField(max_length=256,null=True,blank=True,verbose_name="Nama Panggilan")
	nama_lengkap = models.CharField(max_length=200,null=True,blank=True)
	birthday = models.DateField(auto_now_add=False,blank=True,null=True)
	photo = models.ImageField(upload_to='profile',null=True,blank=True)
	total_poin = models.PositiveSmallIntegerField(default=0)
	total_book = models.PositiveSmallIntegerField(default=0)
	updated_at = models.DateTimeField(auto_now=True)
	created_at = models.DateTimeField(auto_now_add=True)
	no_whatsapp = models.CharField(max_length=50,default="0")
	pekerjaan=models.CharField(max_length=50,default="Swasta")
	alamat = models.CharField(max_length=200,default='jl.')

	def __str__(self):
		return f"{self.nama_lengkap}"
	
	def save(self,*args,**kwargs):
		# extract kalau ada inputan bukan angka difiliter
		nowa = re.findall('\\d+',self.no_whatsapp)
		# simpan kembali no whatsapp mengunakan angka saja.
		self.no_whatsapp="".join(nowa)
		super(UserDetail,self).save(*args,**kwargs)

class Books(models.Model):
	id = models.UUIDField(primary_key=True,editable=False,auto_created=True,default=uuid.uuid4,db_index=True)
	judul = models.CharField(max_length=100,default="",verbose_name="Nama Buku")
	pengarang = models.CharField(max_length=100,default="",verbose_name="Pengarang Buku")
	price = models.PositiveIntegerField(default=0,verbose_name="Harga Buku")
	isbn = models.CharField(max_length=50,default="",verbose_name="Kode ISBN")
	halaman= models.PositiveIntegerField(default=0,verbose_name="Jumlah Halaman")
	deskripsi = models.TextField(default="",verbose_name="Deskripsi Singkat")
	point = models.PositiveIntegerField(default=0,verbose_name="Point")
	pdf_full = models.FileField(upload_to="pdf_full",verbose_name="File PDF Full",blank=True,null=True)
	kategori = models.ForeignKey(Category,on_delete=models.DO_NOTHING)
	view = models.PositiveBigIntegerField(default=0)
	is_update_pdf = models.BooleanField(default=False,verbose_name='IS UPDATE ALL DATA?')
	is_update_info = models.BooleanField(default=False,verbose_name="IS UPDATE INFO ONLY")
	is_best_seller = models.BooleanField(default=True)
	is_active = models.BooleanField(default=True,verbose_name="Aktif (bisa dibeli)",help_text="Nonaktif: buku tetap bisa dibaca pemiliknya / preview, tapi tidak bisa dibeli.")
	updated_at = models.DateTimeField(auto_now=True)
	created_at = models.DateTimeField(auto_now_add=True)
	sinopsis = models.TextField(blank=True,null=True)
	persen_penulis = models.DecimalField(max_digits=5,decimal_places=2,default=60,validators=[MinValueValidator(0),MaxValueValidator(100)],verbose_name="Bagi Hasil Penulis (%)")
	persen_litanas = models.DecimalField(max_digits=5,decimal_places=2,default=40,validators=[MinValueValidator(0),MaxValueValidator(100)],verbose_name="Bagi Hasil Litanas (%)")

	def clean(self):
		super().clean()
		if (self.persen_penulis or 0) + (self.persen_litanas or 0) != 100:
			from django.core.exceptions import ValidationError
			raise ValidationError('Bagi hasil penulis + Litanas harus berjumlah 100%.')

	def save(self,*args,**kwargs):
		if self.is_update_pdf and self.pdf_full!=None:
			try:
				OnSaleBook.objects.filter(book=self).delete()
			except:
				pass
			self.is_update_pdf=False
			super(Books,self).save(*args,**kwargs)

			#road to path
			#lokasi file pdf
			lokasi_pdf = os.path.join(settings.BASE_DIR,"media",self.pdf_full.name)
			#lokasi path extract image
			lokasi_images = os.path.join(settings.BASE_DIR,"media","extract","pdf_full",str(self.id))


			#create direktori baru untuk simpan file extract jpg
			print(f"create direktori start: {datetime.datetime.now()}")
			try:
				os.makedirs(lokasi_images)
			except:
				#hapus list file yang lama
				for f in os.listdir(lokasi_images):
					os.remove(os.path.join(lokasi_images,f))

			#createppm baru
			print(f"create ppm baru start: {datetime.datetime.now()}")
			with open(lokasi_pdf,'rb') as pdf_file:
				images = convert_from_bytes(pdf_file.read(),output_folder=lokasi_images)

			#hitung jumlah halaman otomatis dari hasil ekstrak pdf
			self.halaman = len(images)
			Books.objects.filter(pk=self.pk).update(halaman=self.halaman)

			#simpan setiap file ppm jadi jpg
			print(f"create jpg baru start: {datetime.datetime.now()}")
			for nomor,image in enumerate(images):
				#save as jpeg
				image.save(os.path.join(lokasi_images,str(nomor+1)+".jpg"),"JPEG")

			#hapus file ppm
			print(f"hapus ppm lama start: {datetime.datetime.now()}")
			for f in os.listdir(lokasi_images):
				if os.path.splitext(f)[1]==".ppm":
					os.remove(os.path.join(lokasi_images,f))
			print(f"selesai proses: {datetime.datetime.now()}")

			#hapus file pdfnya
			os.remove(lokasi_pdf)
		elif self.is_update_info:
			OnSaleBook.objects.filter(book=self).delete()
			super(Books,self).save(*args,**kwargs)

	def __str__(self):
		return f"{self.judul}"
	
class MyWishlist(models.Model):
	user = models.ForeignKey(User,on_delete=models.SET_NULL,null=True)
	book = models.ForeignKey(Books,on_delete=models.SET_NULL,null=True)

	class Meta:
		unique_together = ['user','book']
	
	def __str__(self):
		return f"{self.book.judul} - {self.book.pengarang}"
	
class MyCart(models.Model):
	user = models.ForeignKey(User,on_delete=models.SET_NULL,null=True)
	book = models.ForeignKey(Books,on_delete=models.SET_NULL,null=True)
	is_checked = models.BooleanField(default=True)

	class Meta:
		unique_together = ['user','book']
	
	def __str__(self):
		return f"{self.book.judul} - {self.book.pengarang}"

class MyPayment(models.Model):
	payment = models.CharField(max_length=300,default="",primary_key=True,db_index=True)
	user = models.ForeignKey(User,on_delete=models.SET_NULL,null=True)
	total = models.DecimalField(decimal_places=2,max_digits=30,default=0)
	bukti = models.CharField(max_length=300,default="",null=True,blank=True)
	created_at = models.DateTimeField(auto_now_add=True)
	jumlah_buku = models.IntegerField(default=0)
	jumlah_point = models.IntegerField(default=0)
	is_verified = models.BooleanField(default=False)
	is_canceled = models.BooleanField(default=False)
	pemroses = models.CharField(max_length=100,null=True,blank=True)
	updated_at = models.DateTimeField(auto_now=True)

	def __str__(self):
		return f"{self.payment} - {self.user.username} - {self.total}"	
	
	def save(self,*args,**kwargs):
		previous_status = None
		if self.pk:
			try:
				previous_status = MyPayment.objects.get(pk=self.pk)
			except MyPayment.DoesNotExist:
				previous_status = None

		status_changed = (
			previous_status is None
			or previous_status.is_verified != self.is_verified
			or previous_status.is_canceled != self.is_canceled
		)

		super(MyPayment,self).save(*args,**kwargs)
		if not status_changed:
			return

		pemroses = self.pemroses
		if not pemroses and previous_status is not None:
			pemroses = previous_status.pemroses
		if not pemroses and self.user:
			pemroses = self.user.username

		#jika verified
		if self.is_verified and not self.is_canceled:
			#update status buku detail jadi aktif
			mypaymentdetail=MyPaymentDetail.objects.all().filter(payment=self.payment)
			mypaymentdetail.update(is_active=True)
			for d in MyPaymentDetail.objects.filter(payment=self.payment).select_related('book'):
				d.snapshot_share()
			
			mypayment = MyPayment.objects.get(payment=self.payment)
			#tambahkan buku ke UserBook
			
			for detail in mypaymentdetail:
				try:
					userbook = UserBook()
					userbook.id_book = detail.book
					userbook.id_user=self.user
					userbook.payment= mypayment
					userbook.save()
				except Exception as ex:
					print(ex)

			#get jumlah user book
			jml_userbook = UserBook.objects.all().filter(id_user=self.user).count()

			#update jumlah buku
			userdetail,_ = UserDetail.objects.get_or_create(user=self.user)
			userdetail.total_book =jml_userbook
			userdetail.save()

			# buat pesan inbox
			inboxmessage = inboxMessage()
			inboxmessage.user=self.user
			inboxmessage.header="Pembayaran Selesai Dikonfirmasi"
			daftar_buku = [d.book.judul for d in mypaymentdetail.select_related('book') if d.book]
			teks_buku = (" Buku: " + ", ".join(daftar_buku) + ".") if daftar_buku else ""
			inboxmessage.body=f"Selamat kaka, untuk pembayaran sebesar {self.total} untuk nomor invoice {self.payment} sudah selesai dikonfirmasi, dan buku sudah bisa kaka baca.{teks_buku} Terima kasih, Tuhan memberkati!"
			inboxmessage.save()

			kirim_email_pembelian(self, disetujui=True)

			#simpan pemroses
			MyPayment.objects.filter(payment=self.payment).update(
				pemroses=pemroses,
				updated_at=timezone.now()
			)
			self.pemroses=pemroses

		# jika tidak verified
		if not self.is_verified and self.is_canceled:
			#update status buku detail jadi aktif
			mypaymentdetail=MyPaymentDetail.objects.all().filter(payment=self.payment)
			mypaymentdetail.update(is_active=False)
			for d in MyPaymentDetail.objects.filter(payment=self.payment):
				d.reset_share()
			
			#hapus  UserBook
			UserBook.objects.all().filter(payment=MyPayment.objects.get(payment=self.payment)).delete()

			#get jumlah user book
			jml_userbook = UserBook.objects.all().filter(id_user=self.user).count()

			#update jumlah buku
			userdetail,_ = UserDetail.objects.get_or_create(user=self.user)
			userdetail.total_book =jml_userbook
			userdetail.save()

			# buat pesan inbox
			inboxmessage = inboxMessage()
			inboxmessage.user=self.user
			inboxmessage.header="Pembayaran Gagal Dikonfirmasi"
			inboxmessage.body=f"Maaf kaka, untuk pembayaran sebesar {self.total} dengan nomor invoice {self.payment} tidak berhasil diverifikasi, karena bukti transfer tidak sesuai. Boleh kaka kembali kirimkan foto yang sesuai ke nomor whatsapp admin Litanas di nomor: +6281291508616. Terima kasih, Tuhan memberkati!"
			inboxmessage.save()

			if self.user and self.user.email:
				try:
					send_mail(
						"Pembayaran Ditolak",
						format_email_body(f"mohon maaf, untuk pembayaran sebesar Rp.{self.total} dengan nomor invoice {self.payment} tidak berhasil diverifikasi, karena bukti transfer tidak sesuai. \n\nBoleh kaka kembali kirimkan foto yang sesuai ke nomor whatsapp admin Litanas di nomor: +6281291508616."),
						settings.DEFAULT_FROM_EMAIL,
						[self.user.email],
						fail_silently=False
					)
				except Exception as ex:
					print(ex)

			#simpan pemroses
			MyPayment.objects.filter(payment=self.payment).update(
				pemroses=pemroses,
				updated_at=timezone.now()
			)
			self.pemroses=pemroses


class MyPaymentDetail(models.Model):
	payment = models.ForeignKey(MyPayment,on_delete=models.CASCADE)
	book = models.ForeignKey(Books,on_delete=models.SET_NULL,null=True)
	is_active = models.BooleanField(default=False)
	harga = models.DecimalField(decimal_places=2,max_digits=30,default=0)
	# bagi hasil: persentase buku dibekukan (snapshot) saat pembayaran disetujui, jadi perubahan
	# persentase di kemudian hari tidak mengubah transaksi yang sudah lalu.
	persen_penulis = models.DecimalField(max_digits=5,decimal_places=2,default=60)
	persen_litanas = models.DecimalField(max_digits=5,decimal_places=2,default=40)
	bagian_penulis = models.DecimalField(decimal_places=2,max_digits=30,default=0)
	bagian_litanas = models.DecimalField(decimal_places=2,max_digits=30,default=0)

	def snapshot_share(self):
		"""Bekukan persentase buku saat ini dan hitung bagian penulis / Litanas dari harga."""
		from decimal import Decimal, ROUND_HALF_UP
		if self.book_id is None:
			return
		pp = Decimal(self.book.persen_penulis)
		penulis = (Decimal(self.harga) * pp / 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
		self.persen_penulis, self.persen_litanas = pp, Decimal(self.book.persen_litanas)
		self.bagian_penulis, self.bagian_litanas = penulis, Decimal(self.harga) - penulis  # jumlahnya selalu = harga
		self.save(update_fields=['persen_penulis','persen_litanas','bagian_penulis','bagian_litanas'])

	def reset_share(self):
		self.bagian_penulis = self.bagian_litanas = 0
		self.save(update_fields=['bagian_penulis','bagian_litanas'])

	def __str__(self):
		return f"{self.payment.payment} - {self.book.judul}"


class FeaturedBook(models.Model):
	book = models.OneToOneField(Books,on_delete=models.CASCADE)
	start_date = models.DateField(auto_now_add=False, verbose_name="Tanggal Mulai")
	end_date = models.DateField(auto_now_add=False,verbose_name="Tanggal Selesai")
	is_active = models.BooleanField(default=True, verbose_name="IS ACTIVE?")
	header = models.CharField(default="",blank=False,null=False,max_length=50)
	body = models.CharField(default="",null=False,blank=False,max_length=100)
	updated_at = models.DateTimeField(auto_now=True)
	created_at = models.DateTimeField(auto_now_add=True)

	def __str__(self):
		return f"{self.book.judul} - {self.header} - {self.body}"

class OnSaleBook(models.Model):
	book = models.OneToOneField(Books,on_delete=models.CASCADE)
	start_date = models.DateField(auto_now_add=False, verbose_name="Tanggal Mulai")
	end_date = models.DateField(auto_now_add=False,verbose_name="Tanggal Selesai")
	is_active = models.BooleanField(default=True, verbose_name="IS ACTIVE?")
	discount = models.DecimalField(decimal_places=2,max_digits=4)
	header = models.CharField(default="",blank=False,null=False,max_length=50)
	body = models.CharField(default="",null=False,blank=False,max_length=100)
	nett_price = models.DecimalField(max_digits=15,decimal_places=2,default=0)
	updated_at = models.DateTimeField(auto_now=True)
	created_at = models.DateTimeField(auto_now_add=True)

	def save(self,*args,**kwargs):
		self.nett_price=int(self.book.price-self.discount*self.book.price/100)
		super(OnSaleBook,self).save(*args,**kwargs)


class BooksPrevJPG(models.Model):
	id_books = models.ForeignKey(Books,on_delete=models.CASCADE)
	halaman = models.PositiveSmallIntegerField(default=0)
	image = models.ImageField(upload_to=id_books)

class BooksFullJPG(models.Model):
	id_books = models.ForeignKey(Books,on_delete=models.CASCADE)
	halaman = models.PositiveSmallIntegerField(default=0)
	image = models.ImageField(upload_to=id_books)

class BookReview(models.Model):
	id = models.UUIDField(primary_key=True,auto_created=True,editable=False)
	id_buku = models.ForeignKey(Books,on_delete=models.RESTRICT,related_name="id_buku")
	id_customer = models.ForeignKey(UserDetail,on_delete=models.RESTRICT)
	review = models.TextField(max_length=200)
	updated_review = models.DateField(auto_now_add=True)
	is_published = models.BooleanField(default=False)


	def __str__(self):
		return f"{self.id_customer.nama_lengkap}"

	class Meta:
		unique_together = ['id_buku','id_customer']

		

class UserBook(models.Model):
	id_book = models.ForeignKey(Books,on_delete=models.RESTRICT)
	id_user = models.ForeignKey(User,on_delete=models.CASCADE,related_name="id_user",null=True,blank=True)
	last_page = models.PositiveSmallIntegerField(default=0)
	payment = models.ForeignKey(MyPayment,on_delete=models.RESTRICT,related_name="payment_book")

	def __str__(self):
		return f"{self.id_book}"
	
	class Meta:
		unique_together = ['id_book','id_user']

class customerBookmark(models.Model):
	id_bookmark = models.UUIDField(primary_key=True,auto_created=True,editable=False)
	id_userbook = models.ForeignKey(UserBook,on_delete=models.RESTRICT)
	page = models.PositiveSmallIntegerField(default=1)
	color = models.CharField(max_length=20,choices=colornya)
	note = models.TextField(max_length=2000,null=True,blank=True)
	is_penting = models.BooleanField(default=False)

	def __str__(self):
		return f"{self.note}"
	
	class Meta:
		unique_together = ['page','id_userbook']

class PageReview(models.Model):
	id = models.UUIDField(auto_created=True,primary_key=True,editable=False,default=uuid.uuid4)
	user = models.OneToOneField(User,on_delete=models.DO_NOTHING)
	review = models.CharField(max_length=400,null=True,blank=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)
	is_active = models.BooleanField(default=False)  # baru tampil setelah dimoderasi di /cms/

	def __str__(self):
		return f"{self.user.userdetail.nama_lengkap} - {self.review}"

class QrisCode(models.Model):
	"""Kode QRIS pembayaran yang dikelola dari CMS. Satu yang aktif per tujuan; riwayat disimpan
	supaya bisa diaktifkan kembali. Jika belum ada yang aktif, halaman memakai static/images/qris.jpg."""
	TUJUAN_CHOICES = [('pembelian', 'Pembelian Buku'), ('donasi', 'Donasi')]
	tujuan = models.CharField(max_length=20, choices=TUJUAN_CHOICES, db_index=True)
	gambar = models.ImageField(upload_to='qris')
	keterangan = models.CharField(max_length=200, blank=True, default='')
	is_active = models.BooleanField(default=False)
	pemroses = models.CharField(max_length=100, blank=True, default='')
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		ordering = ['-created_at']

	def __str__(self):
		return f"{self.get_tujuan_display()} - {self.created_at:%Y-%m-%d %H:%M}"

	@property
	def url(self):
		return '/media/' + self.gambar.name


QRIS_DEFAULT_KETERANGAN = 'QRIS bawaan (default)'


def ensure_default_qris(tujuan):
	"""Belum ada QRIS sama sekali untuk tujuan ini -> buat default dari static/images/qris.jpg,
	aktif dan berketerangan 'QRIS bawaan (default)'. Mengembalikan QRIS aktif (atau None)."""
	from django.conf import settings
	from django.contrib.staticfiles import finders
	from django.core.files.base import ContentFile
	import os
	if tujuan not in dict(QrisCode.TUJUAN_CHOICES):
		return None
	cur = QrisCode.objects.filter(tujuan=tujuan, is_active=True).first()
	if cur or QrisCode.objects.filter(tujuan=tujuan).exists():
		return cur
	src = finders.find('images/qris.jpg') or os.path.join(settings.STATIC_ROOT, 'images', 'qris.jpg')
	if not src or not os.path.isfile(src):
		return None
	with open(src, 'rb') as fh:
		data = fh.read()
	q = QrisCode(tujuan=tujuan, keterangan=QRIS_DEFAULT_KETERANGAN, is_active=True, pemroses='sistem')
	q.gambar.save(f'default-{tujuan}.jpg', ContentFile(data), save=False)
	q.save()
	return q


def qris_url(tujuan):
	"""URL gambar QRIS aktif untuk 'pembelian' / 'donasi'. Belum ada -> dibuatkan default dulu;
	kalau file bawaan pun tidak ada, jatuh ke URL statis."""
	from django.templatetags.static import static
	q = ensure_default_qris(tujuan)
	return q.url if q else static('images/qris.jpg')


class Pengumuman(models.Model):
	pengumuman = models.CharField(max_length=255,default="",blank=False,null=False)

	def save(self,*args,**kwargs):
		self.pengumuman = self.pengumuman.upper()
		super(Pengumuman,self).save(*args,**kwargs)


class Instagram(models.Model):
	gambar = models.ImageField(upload_to="gambar_instagram",blank=False,null=False)
	link = models.CharField(max_length=200,default="")
	is_active = models.BooleanField(default=True)


class LupaPassword(models.Model):
	id = models.UUIDField(editable=False,auto_created=True,default=uuid.uuid4,primary_key=True)
	email = models.CharField(max_length=200,default="")
	is_used = models.BooleanField(default=False)
	created_at = models.DateTimeField(auto_now_add=True)
	expired = models.DateTimeField(auto_now_add=False)

	def save(self,*args,**kwargs):
		self.expired=datetime.datetime.now() + datetime.timedelta(minutes=settings.EXPIRED_MINUTES)
		super(LupaPassword,self).save(*args,**kwargs)

	def __str__(self):
		return f"{self.email} - {self.is_used} - {self.expired}"

class PendaftaranBaru(models.Model):
	id = models.UUIDField(editable=False,auto_created=True,default=uuid.uuid4,primary_key=True)
	email = models.CharField(max_length=200,default="")
	is_used = models.BooleanField(default=False)
	created_at = models.DateTimeField(auto_now_add=True)
	expired = models.DateTimeField(auto_now_add=False)

	def save(self,*args,**kwargs):
		self.expired=datetime.datetime.now() + datetime.timedelta(minutes=settings.EXPIRED_MINUTES)
		super(PendaftaranBaru,self).save(*args,**kwargs)

	def __str__(self):
		return f"{self.email} - {self.is_used} - {self.expired}"

class BannerIklan(models.Model):
	id =models.UUIDField(primary_key=True,editable=False,auto_created=True,default=uuid.uuid4)
	gambar = models.ImageField(upload_to="iklan_pc",null=True,blank=True)
	start_live = models.DateTimeField(auto_now_add=False,blank=True,null=True)
	end_live = models.DateTimeField(auto_now_add=False,blank=True,null=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)
	link = models.CharField(max_length=200,default="https://")
	header = models.CharField(max_length=200,default="")
	body = models.CharField(max_length=200,default="")

	def __str__(self):
		return f"{self.header} - {self.link} - {self.start_live} - {self.end_live}"

class inboxMessage(models.Model):
	user = models.ForeignKey(User,on_delete=models.RESTRICT)
	header = models.CharField(max_length=50,default="")
	body = models.CharField(max_length=200,default="")
	created_at = models.DateTimeField(auto_now_add=True)
	expired_at = models.DateTimeField(auto_now_add=True)

	def save(self,*args,**kwargs):
		super(inboxMessage,self).save(*args,**kwargs)
		self.expired_at = self.created_at + datetime.timedelta(weeks=52)
		super(inboxMessage,self).save(*args,**kwargs)

	def __str__(self):
		return f"{self.user} - {self.header} - {self.body} "


TIPE_BLOGS = [
	('Renungan','Renungan'),
	('Kisah Buku','Kisah Buku'),
	('Coretan Pena','Coretan Pena')
]

class Blogs(models.Model):
	id = models.UUIDField(auto_created=True,primary_key=True,editable=False,default=uuid.uuid4)
	tipe = models.CharField(max_length=20,choices=TIPE_BLOGS,default="Renungan")
	author = models.ForeignKey(User,on_delete=models.RESTRICT,verbose_name="Pengarang")
	image = models.ImageField(upload_to='blogs',null=True,blank=True,verbose_name="Gambar Tema Blog")
	header = models.CharField(max_length=50,verbose_name="Judul Blog")
	body = models.TextField(verbose_name="Isi Blog")
	is_active = models.BooleanField(default=True)
	view = models.PositiveBigIntegerField(default=0)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	def __str__(self):
		return f"{self.author} - {self.header}"


class BlogPost(models.Model):
	"""Blog yang diisi admin/superadmin lewat /cms/ (terpisah dari Coretan Pena / artikel)."""
	id = models.UUIDField(primary_key=True, editable=False, default=uuid.uuid4)
	judul = models.CharField(max_length=150, verbose_name="Judul")
	pengarang = models.CharField(max_length=100, verbose_name="Pengarang")
	isi = models.TextField(verbose_name="Isi Blog", blank=True, default="")
	is_archived = models.BooleanField(default=False, verbose_name="Diarsipkan")
	view = models.PositiveBigIntegerField(default=0, verbose_name="Jumlah Dilihat")
	created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ['-created_at']

	def __str__(self):
		return f"{self.pengarang} - {self.judul}"

	@property
	def cover(self):
		first = self.images.first()
		return first.image if first else None


class BlogPostImage(models.Model):
	post = models.ForeignKey(BlogPost, on_delete=models.CASCADE, related_name='images')
	image = models.ImageField(upload_to='blog_posts')
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		ordering = ['created_at', 'id']

	def __str__(self):
		return f"{self.post.judul} - {self.image.name}"


class BlogComment(models.Model):
	id = models.UUIDField(auto_created=True, primary_key=True, editable=False, default=uuid.uuid4)
	blog = models.ForeignKey(Blogs, on_delete=models.CASCADE, related_name='comments')
	user = models.ForeignKey(User, on_delete=models.CASCADE)
	comment = models.TextField(max_length=1000)
	is_active = models.BooleanField(default=True)
	is_publish = models.BooleanField(default=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	def __str__(self):
		return f"{self.user.username} - {self.blog.header}"


class BookComment(models.Model):
	id = models.UUIDField(auto_created=True, primary_key=True, editable=False, default=uuid.uuid4)
	book = models.ForeignKey(Books, on_delete=models.CASCADE, related_name='comments')
	user = models.ForeignKey(User, on_delete=models.CASCADE)
	comment = models.TextField(max_length=1000)
	is_active = models.BooleanField(default=True)
	is_publish = models.BooleanField(default=False)  # baru tampil setelah dimoderasi di /cms/
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	def __str__(self):
		return f"{self.user.username} - {self.book.judul}"

class DaftarPayment(models.Model):
	user = models.ForeignKey(User,on_delete=models.RESTRICT)
	payment = models.ForeignKey(MyPayment,on_delete=models.RESTRICT,related_name="Pembayaran")
	sisa = models.IntegerField(default=0)
	tgl_trf_sisa = models.DateTimeField(auto_now_add=False,null=True,blank=True)
	pemroses = models.CharField(max_length=100,null=True,blank=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)


class MyDonation(models.Model):
	donation = models.UUIDField(auto_created=True,default=uuid.uuid4,primary_key=True,db_index=True)
	initial = models.CharField(max_length=100)
	nilai = models.DecimalField(decimal_places=2,max_digits=30,default=0)
	email = models.EmailField(max_length=200)
	bukti = models.ImageField(upload_to='donation')
	keterangan = models.CharField(max_length=200,default="")
	is_verified = models.BooleanField(default=False)
	is_canceled = models.BooleanField(default=False)
	pemroses = models.CharField(max_length=100,null=True,blank=True)
	updated_at = models.DateTimeField(auto_now=True)
	created_at = models.DateTimeField(auto_now_add=True)

	def save(self,*args,**kwargs):
		previous_status = None
		if self.pk:
			try:
				previous_status = MyDonation.objects.get(pk=self.pk)
			except MyDonation.DoesNotExist:
				previous_status = None

		status_changed = (
			previous_status is None
			or previous_status.is_verified != self.is_verified
			or previous_status.is_canceled != self.is_canceled
		)

		super(MyDonation,self).save(*args,**kwargs)

		if not status_changed:
			return

		status=""
		is_ok=False
		if self.is_verified and not self.is_canceled:
			is_ok=True
			status=" sudah berhasil diverifikasi oleh admin. "
		elif self.is_canceled:
			status=" tidak dapat diverifikasi oleh admin, karena bukti transfer tidak sesuai. "
		else:
			status =" sedang dalam verifikasi admin, mohon menunggu. "

		# kirimkan email
        #send email again
		subject = "Terima Kasih Donasi Anda"
		if is_ok:
			message = format_email_body(f"terima kasih untuk donasi yang kaka berikan sebesar Rp.{self.nilai}. \n\nStatus donasi kaka{status}\n\nSemoga melalui donasi yang kaka berikan pelayanan Litanas ini boleh semakin berkembang dan memberkati banyak orang.", sapaan=f"Ka {self.initial}")
		else:
			message = format_email_body(f"terima kasih untuk donasi yang kaka berikan sebesar Rp.{self.nilai}. \n\nStatus donasi kaka{status}\n\nApabila admin sudah selesai melakukan verifikasi, akan diberikan konfirmasi via email kembali. \n\nSemoga melalui donasi yang kaka berikan pelayanan Litanas ini boleh semakin berkembang dan memberkati banyak orang.", sapaan=f"Ka {self.initial}")
		from_email = settings.DEFAULT_FROM_EMAIL

		try:
			send_mail(
					subject,
					message,
					from_email,
					[f"{self.email}"],
					fail_silently=False
				)
		except Exception as ex:
			print(ex)

	def __str__(self):
		return f"{self.initial} - {self.email} - {self.nilai}"

class CmsActivityLog(models.Model):
	user = models.ForeignKey(User,on_delete=models.SET_NULL,null=True,blank=True)
	module = models.CharField(max_length=50,default="",blank=True)
	action = models.CharField(max_length=255,default="")
	ip_address = models.GenericIPAddressField(null=True,blank=True)
	created_at = models.DateTimeField(auto_now_add=True,db_index=True)

	class Meta:
		ordering = ['-created_at']

	def __str__(self):
		return f"{self.action}"


class SiteVisit(models.Model):
	"""Satu baris per pengunjung unik per hari per sumber (web / mobile)."""
	SOURCE_CHOICES = [('web', 'Website'), ('mobile', 'Mobile')]

	source = models.CharField(max_length=10,choices=SOURCE_CHOICES)
	visitor_key = models.CharField(max_length=64)
	date = models.DateField(db_index=True)
	hits = models.PositiveIntegerField(default=1)
	ip_address = models.GenericIPAddressField(null=True,blank=True)
	device = models.CharField(max_length=100,blank=True,default="",help_text="Perangkat, OS, dan browser")
	user_agent = models.CharField(max_length=300,blank=True,default="")
	last_seen = models.DateTimeField(auto_now=True)

	class Meta:
		unique_together = ('source','visitor_key','date')


class MobileBroadcast(models.Model):
	"""Pengumuman / promo yang dikirim ke semua pengguna aplikasi Android (diambil lewat polling)."""
	JENIS = [('pengumuman', 'Pengumuman'), ('promo', 'Promo')]
	jenis = models.CharField(max_length=12, choices=JENIS, default='pengumuman')
	header = models.CharField(max_length=50)
	body = models.CharField(max_length=200)
	is_active = models.BooleanField(default=True)
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		ordering = ['-id']

	def __str__(self):
		return f"[{self.jenis}] {self.header}"
