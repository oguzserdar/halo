module engine_9d9088 (
    input clk,
    input rst,
    input [1:0] a,
    output [1:0] q
);
  reg [1:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (rst) st <= 2'd0;
    else
      case (st)
        2'd0: case (a) 2'd0: st <= 2'd2; 2'd1: st <= 2'd0; 2'd2: st <= 2'd1; 2'd3: st <= 2'd0; endcase
        2'd1: case (a) 2'd0: st <= 2'd0; 2'd1: st <= 2'd1; 2'd2: st <= 2'd1; 2'd3: st <= 2'd2; endcase
        2'd2: case (a) 2'd0: st <= 2'd2; 2'd1: st <= 2'd0; 2'd2: st <= 2'd1; 2'd3: st <= 2'd2; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 2'd0;
      2'd1: o = 2'd2;
      2'd2: o = 2'd1;
      default: o = 2'd0;
    endcase
  end
  assign q = o;
endmodule
