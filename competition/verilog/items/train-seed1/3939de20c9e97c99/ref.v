module core_754976 (
    input clk,
    input rst,
    input en,
    input din,
    output reg [5:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 6'd0;
    else if (en) q <= {din, q[5:1]};
  end
endmodule
