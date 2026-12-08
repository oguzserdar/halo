module core_8c02a3 (
    input [3:0] a,
    output reg [14:0] q
);
  integer i;
  always @* begin
    for (i = 0; i < 15; i = i + 1)
      q[i] = (a > i);
  end
endmodule
