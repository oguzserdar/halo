module core_7ffea6 (
    input clk,
    input rst,
    input en,
    input din,
    output reg [7:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 8'd0;
    else if (en) q <= {din, q[7:1]};
  end
endmodule
