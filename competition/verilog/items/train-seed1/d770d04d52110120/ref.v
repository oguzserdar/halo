module core_c3805c (
    input clk,
    input rst,
    input en,
    input din,
    output reg [3:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 4'd0;
    else if (en) q <= {din, q[3:1]};
  end
endmodule
